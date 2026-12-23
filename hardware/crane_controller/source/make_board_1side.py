"""Builds the one-sided version of the board (../one_side/) for a workshop without plated holes.

Run with KiCad 10's own Python:  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" make_board_1side.py [--route]
Same schematic, size, screw holes and edge terminals as the 2-layer board. All copper is on the solder side; GND is
made of tracks: motor GND straight to battery -, the load cell amplifier on its own track to the Nano. Wire
jumpers are drawn as straight tracks on the parts side. The 2-layer board is not touched. Places and routes are saved in one_side_places.txt
(found by a search for few crossings) and one_side_routes.txt; --route searches new routes (3 minutes, needs g++).
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pcbnew

import make_board as mb

OUT = mb.OUT / "one_side"
NAME = "crane_controller_1side"
G, RULE, CLEAR, EDGE, HOLE_CLEAR = 0.5, 0.35, 0.5, 0.8, 0.6      # mm; CLEAR is what the router keeps
TRACK, LAND, LAND_DRILL, WIRE, WIRE_GAP, JUMP = 0.7, 2.0, 0.9, 0.6, 1.4, 75      # JUMP: price of a jumper end, in cells
# places: ref, x, y (mm), quarter turns from make_board.PLACE. routes: the router's result, 0.5 mm cells: layer x y ...
PLACES, ROUTES = (Path(__file__).with_name(f"one_side_{n}.txt") for n in ("places", "routes"))
OVER_WIRES = {"U3", "U7"}                            # on sockets: a jumper may pass below
WIDTHS = {"/BAT_IN": 2.5, "/BAT_PROT": 2.5, "/FUSED": 2.5, "+12V": 2.5, "/VIN_7V5": 1.2, "+5V": 1.0}
ANALOG = "U3.4 U1.4 U2.4 U2.5 R2.2 C1.2 C2.2 J7.2"
# net split into groups that meet only at a shared pad: (width, pads); "*" = every other pad of the net
SPLIT = {"GND": [(2.5, "J34.2 J1.2"), (2.0, "J1.2 U6.2"), (1.0, ANALOG), (1.0, "U6.2 U6.4 U3.29 U3.4 *")],
         "+12V_MOT": [(2.5, "J34.1 J3.2"), (TRACK, "J3.2 R4.1")]}


def problem(board, path):
    """Writes the router's input.  @param board Placed board.  @param path File.  @return {group name: (net, width)}."""
    rows = [f"size {mb.W} {mb.H} {G} {CLEAR} {EDGE} {HOLE_CLEAR} {LAND} {WIRE_GAP} {JUMP}",
            "keepout " + " ".join(map(str, mb.ANTENNA))]
    index, nets, groups = {}, {}, {}

    def xy(p):
        """@param p KiCad point.  @return Board mm."""
        return pcbnew.ToMM(p.x) - mb.OX, pcbnew.ToMM(p.y) - mb.OY

    for fp in board.GetFootprints():
        ref = fp.GetReference()
        if ref not in OVER_WIRES and ref[0] != "H":
            b = fp.GetCourtyard(pcbnew.F_CrtYd).BBox()
            rows.append("body {:.3f} {:.3f} {:.3f} {:.3f}".format(*xy(b.GetOrigin()), *xy(b.GetEnd())))
        for p in fp.Pads():
            (x, y), b = xy(p.GetPosition()), p.GetBoundingBox()
            hw, hh = pcbnew.ToMM(b.GetWidth()) / 2, pcbnew.ToMM(b.GetHeight()) / 2
            r = 0 if p.GetShape() in (pcbnew.PAD_SHAPE_RECT, pcbnew.PAD_SHAPE_ROUNDRECT) else min(hw, hh)
            net, k = p.GetNetname(), len(index)
            index[k] = (x, y)
            nets.setdefault(net, []).append((f"{ref}.{p.GetNumber()}", k))
            rows.append(f"pad {x:.4f} {y:.4f} {hw:.4f} {hh:.4f} {r:.4f} "
                        f"{int(p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH)} {list(nets).index(net)}")
    for net, pads in nets.items():
        if not net or len(pads) < 2:
            continue
        named = {n for _, names in SPLIT.get(net, []) for n in names.split()}
        for i, (width, names) in enumerate(SPLIT.get(net, [(WIDTHS.get(net, TRACK), "*")])):
            use = [k for n in names.split() for name, k in pads if name == n or n == "*" and name not in named]
            name = f"{net}:{i}".replace(" ", "_")
            groups[name] = (net, width)
            rows.append(f"group {name} {list(nets).index(net)} {width} " + " ".join(map(str, use)))
    path.write_text("\n".join(rows) + "\n")
    return groups, list(index.values())


def add_routes(board, nets, groups, pads, path):
    """Adds the router's result to the board.  @param board Board.  @param nets {name: net}.  @param groups problem().
    @param pads Pad centres.  @param path Result file.  @return Number of jumpers."""
    centre = {(round(x / G), round(y / G)): (x, y) for x, y in pads}
    jumpers = 0
    for row in path.read_text().splitlines():
        name, *rest = row.split()
        net, width = groups[name]
        pts = [tuple(map(int, rest[i:i + 3])) for i in range(0, len(rest), 3)]
        runs, run = [], [pts[0]]
        for a, b in zip(pts, pts[1:]):
            if a[0] != b[0]:
                runs.append(run)
                run = [b]
            else:
                run.append(b)
        runs.append(run)
        for run in runs:
            high = run[0][0] == 1
            corners = [q for i, q in enumerate(run) if i in (0, len(run) - 1) or
                       (q[1] - run[i - 1][1], q[2] - run[i - 1][2]) != (run[i + 1][1] - q[1], run[i + 1][2] - q[2])]
            mm = [(x * G, y * G) for _, x, y in corners]
            if run[0] == pts[0]:
                mm[0] = centre.get(corners[0][1:], mm[0])
            if run[-1] == pts[-1]:
                mm[-1] = centre.get(corners[-1][1:], mm[-1])
            for a, b in zip(mm, mm[1:]):
                t = pcbnew.PCB_TRACK(board)
                t.SetStart(mb.at(*a))
                t.SetEnd(mb.at(*b))
                t.SetWidth(mb.mm(WIRE if high else width))
                t.SetLayer(pcbnew.F_Cu if high else pcbnew.B_Cu)
                t.SetNet(nets[net])
                board.Add(t)
            if high:
                jumpers += 1
                for p in (mm[0], mm[-1]):
                    v = pcbnew.PCB_VIA(board)
                    v.SetPosition(mb.at(*p))
                    v.SetWidth(mb.mm(LAND))
                    v.SetDrill(mb.mm(LAND_DRILL))
                    v.SetNet(nets[net])
                    board.Add(v)
    return jumpers


def project():
    """Writes the project file with this board's rules.  @return None."""
    pro = json.loads((mb.OUT / "crane_controller.kicad_pro").read_text(encoding="utf-8"))
    settings = pro["board"]["design_settings"]
    settings["rules"].update(min_clearance=RULE, min_track_width=WIRE, min_copper_edge_clearance=0.7,
                             min_through_hole_diameter=0.8, min_via_diameter=LAND, min_via_annular_width=0.4)
    settings.setdefault("rule_severities", {})["lib_footprint_mismatch"] = "ignore"     # pads are enlarged
    for c in pro["net_settings"]["classes"]:
        c.update(clearance=RULE, via_diameter=LAND, via_drill=LAND_DRILL, track_width=TRACK)
    pro["meta"]["filename"] = f"{NAME}.kicad_pro"
    (OUT / f"{NAME}.kicad_pro").write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8")


def placed():
    """Creates the board with every part in its place.  @return (board, {net name: net})."""
    for row in PLACES.read_text().splitlines():
        ref, x, y, turn = row.split()
        mb.PLACE[ref] = (float(x), float(y), mb.PLACE[ref][2] + 90 * int(turn))
    comps, pins = mb.netlist()
    board = pcbnew.CreateEmptyBoard()
    mb.outline(board)
    nets = mb.place(board, comps, pins)
    for fp in board.GetFootprints():
        least = 2.0 if fp.GetReference()[0] == "R" else 1.6 if fp.GetReference() == "C5" else 1.9
        for p in fp.Pads():                          # bigger pads: on one side only the glue holds them
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
                w, h = (max(pcbnew.ToMM(v), least) for v in (p.GetSize().x, p.GetSize().y))
                p.SetSize(pcbnew.VECTOR2I(mb.mm(w), mb.mm(h)))
    return board, nets


def main():
    """Places, routes and saves the board.  @return None."""
    OUT.mkdir(exist_ok=True)
    board, nets = placed()
    with tempfile.TemporaryDirectory() as d:
        exe, src = Path(d) / "router.exe", Path(d) / "problem.txt"
        groups, pads = problem(board, src)
        if "--route" in sys.argv:
            subprocess.run([shutil.which("g++"), "-O3", "-std=c++17", "-pthread", "-static", "-o", str(exe),
                            str(Path(__file__).with_name("router_1side.cpp"))], check=True)
            if subprocess.run([str(exe), str(src), str(ROUTES), "6", "6", "60", "120"]).returncode:
                sys.exit("the router found no solution")
    jumpers = add_routes(board, nets, groups, pads, ROUTES)
    x0, y0, x1, y1 = mb.ANTENNA
    mb.zone(board, [pcbnew.F_Cu, pcbnew.B_Cu], [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    pcbnew.SaveBoard(str(OUT / f"{NAME}.kicad_pcb"), board, True)
    project()
    print("wrote", NAME, jumpers, "jumpers")
    sys.stdout.flush()
    os._exit(0)                                      # KiCad's Python can crash while closing down


if __name__ == "__main__":
    main()
