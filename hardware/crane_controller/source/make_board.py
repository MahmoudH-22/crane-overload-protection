"""Builds the crane controller PCB (2 layers, 120 x 90 mm) from the schematic: placement and tracks.

GND is made of tracks too (no copper fill): see SPLIT.

Run with KiCad 10's own Python, from any folder:
    "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" make_board.py [--place]
--place stops after the placement (no tracks). Writes ../crane_controller.kicad_pcb. Once the board is edited by hand
in KiCad, do not run this again: it overwrites the board.
Positions are in board millimetres: x 0 = back-panel edge, 120 = battery edge; y 0 = divider-rib edge.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import pcbnew

import router
from check_schematic import kid, kids, parse

OUT = Path(__file__).resolve().parent.parent
KICAD = Path(sys.executable).resolve().parent
FOOTPRINTS = KICAD.parent / "share" / "kicad" / "footprints"
W, H = 120.0, 90.0
OX, OY = 50.0, 50.0                                  # board corner on the KiCad page

# reference: (x, y of the courtyard centre, rotation in degrees, counter-clockwise)
PLACE = {
    # right edge + the band above the power modules: battery -> D1 -> F1 -> switch
    "J1": (115.25, 39.5, 90), "D1": (104.3, 41.6, 0), "F1": (87.4, 41.6, 180), "J2": (69.75, 39.4, 180),
    "J3": (115.25, 59.0, 90), "J34": (115.25, 70.5, 90), "U6": (55.7, 67.1, -90),
    # load cell amplifier
    "J7": (4.95, 25.2, -90), "RG1": (12.2, 28.0, 90), "U1": (19.4, 28.0, 90), "C1": (19.4, 20.8, 0),
    "U2": (30.6, 28.0, 90), "C2": (30.6, 20.8, 0), "R1": (18.0, 36.0, 0), "R2": (30.8, 36.0, 0),
    # Nano; its filter, E-stop divider and 5 V capacitor below it
    "U3": (21.7, 51.2, -90), "C3": (15.0, 63.4, 180), "R3": (25.4, 62.3, 180), "R4": (38.2, 62.3, 180),
    "R5": (38.2, 65.6, 0), "C5": (36.0, 71.6, 0),
    # Bluetooth, encoder pull-ups, L298N control lines
    "U7": (47.2, 10.0, 0), "R10": (47.0, 27.2, 90), "R11": (50.2, 27.2, 90), "R12": (53.4, 27.2, 90),
    "R13": (56.6, 27.2, 90), "R6": (59.8, 27.2, 90), "R14": (63.0, 27.2, 90), "J14": (115.25, 18.0, 90),
    "J15": (46.6, 37.6, 90),
    # sensors and the panel
    "J17": (15.6, 85.0, 0), "J19": (30.0, 85.0, 0), "J18": (13.9, 77.2, 0), "J24": (30.0, 77.4, 90),
    "J26": (82.0, 35.0, 90), "J25": (94.0, 35.0, 90), "J30": (79.4, 30.6, 90), "J31": (88.0, 30.6, 90),
    # M3 corner holes (bottom-plate pattern 110 x 80) and the L298N's 37 x 37 pattern
    "H1": (5, 5, 0), "H2": (115, 5, 0), "H3": (5, 85, 0), "H4": (115, 85, 0),
    "H5": (70.3, 49, 0), "H6": (107.3, 49, 0), "H7": (70.3, 86, 0), "H8": (107.3, 86, 0),
}
# net -> track width in mm, the others router.TRACK (labels carry KiCad's sheet prefix "/"). 2 A needs about 0.8 mm.
POWER = {"/BAT_IN": 2.0, "/BAT_PROT": 2.0, "/FUSED": 2.0, "+12V": 2.0, "+12V_MOT": 2.0, "/VIN_7V5": 1.0, "+5V": 0.8}
# GND branches (width, pads) that meet only at a shared pad, so the motor current stays out of the sensors' ground:
# motor -> battery -, LM2596 -> battery -, load cell amplifier -> Nano, everything else ("*") -> LM2596 and Nano
SPLIT = {"GND": [(2.0, "J34.2 J1.2"), (1.5, "J1.2 U6.2"), (0.8, "U3.4 U1.4 U2.4 U2.5 R2.2 C1.2 C2.2 C3.2 J7.2"),
                 (0.8, "U6.2 U6.4 U3.29 U3.4 *")]}
ANTENNA = (77.0, 0.0, 89.0, 19.5)                    # no copper under the HC-05's antenna end


def mm(v):
    """@param v Millimetres.  @return KiCad internal units."""
    return pcbnew.FromMM(float(v))


def at(x, y):
    """@param x, y Board millimetres.  @return KiCad point."""
    return pcbnew.VECTOR2I(mm(x + OX), mm(y + OY))


def netlist():
    """Exports the schematic's netlist with kicad-cli.

    @return ({ref: (footprint, value, uuid, description)}, {(ref, pin): net}).
    """
    with tempfile.TemporaryDirectory() as d:
        path = Path(d) / "n.net"
        subprocess.run([str(KICAD / "kicad-cli.exe"), "sch", "export", "netlist", "-o", str(path),
                        str(OUT / "crane_controller.kicad_sch")], check=True, stdout=subprocess.DEVNULL)
        tree = parse(path.read_text(encoding="utf-8"))
    comps, pins = {}, {}
    for c in kids(kid(tree, "components"), "comp"):
        fp = kid(c, "footprint")
        if fp and fp[1:] and fp[1]:
            comps[kid(c, "ref")[1]] = (fp[1], kid(c, "value")[1], kid(c, "tstamps")[1],
                                      (kid(c, "description") or ["", ""])[1])
    for n in kids(kid(tree, "nets"), "net"):
        for node in kids(n, "node"):
            pins[(kid(node, "ref")[1], kid(node, "pin")[1])] = kid(n, "name")[1]
    return comps, pins


def add_line(board, layer, a, b, width):
    """@param board Board.  @param layer Layer.  @param a, b End points (board mm).  @param width mm.  @return None."""
    s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_SEGMENT)
    s.SetStart(at(*a))
    s.SetEnd(at(*b))
    s.SetLayer(layer)
    s.SetWidth(mm(width))
    board.Add(s)


def add_text(board, text, x, y, size=1.0, layer=pcbnew.F_SilkS):
    """@param board Board.  @param text Text.  @param x, y Centre.  @param size Height.  @param layer Layer.
    @return None."""
    t = pcbnew.PCB_TEXT(board)
    t.SetText(text)
    t.SetPosition(at(x, y))
    t.SetTextSize(pcbnew.VECTOR2I(mm(size), mm(size)))
    t.SetTextThickness(mm(size * 0.15))
    t.SetLayer(layer)
    board.Add(t)


def outline(board):
    """120 x 90 mm board edge with 3 mm corners.  @param board Board.  @return None."""
    r, e = 3.0, pcbnew.Edge_Cuts
    for a, b in (((r, 0), (W - r, 0)), ((W, r), (W, H - r)), ((W - r, H), (r, H)), ((0, H - r), (0, r))):
        add_line(board, e, a, b, 0.1)
    k = r * (1 - 2 ** -0.5)
    for a, m, b in (((0, r), (k, k), (r, 0)), ((W - r, 0), (W - k, k), (W, r)),
                    ((W, H - r), (W - k, H - k), (W - r, H)), ((r, H), (k, H - k), (0, H - r))):
        s = pcbnew.PCB_SHAPE(board, pcbnew.SHAPE_T_ARC)
        s.SetArcGeometry(at(*a), at(*m), at(*b))
        s.SetLayer(e)
        s.SetWidth(mm(0.1))
        board.Add(s)


def zone(board, layers, corners):
    """Adds an area without copper.

    @param board Board.  @param layers Layer list.  @param corners Points.  @return Zone.
    """
    z = pcbnew.ZONE(board)
    ls = pcbnew.LSET()
    for layer in layers:
        ls.AddLayer(layer)
    z.SetLayerSet(ls)
    z.Outline().NewOutline()
    for x, y in corners:
        z.Outline().Append(at(x, y))
    z.SetIsRuleArea(True)
    z.SetDoNotAllowZoneFills(True)
    z.SetDoNotAllowTracks(True)
    z.SetDoNotAllowVias(True)
    z.SetDoNotAllowPads(False)
    z.SetDoNotAllowFootprints(False)
    board.Add(z)
    return z


def place(board, comps, pins):
    """Loads every footprint, gives its pads their nets and puts it in place.

    @param board Board.  @param comps, pins From netlist().  @return {net name: net item}.
    """
    assert set(comps) == set(PLACE), set(comps) ^ set(PLACE)
    nets = {}
    for name in sorted(set(pins.values())):
        nets[name] = pcbnew.NETINFO_ITEM(board, name)
        board.Add(nets[name])
    for ref, (fpid, value, uid, description) in comps.items():
        lib, name = fpid.split(":")
        folder = OUT / "crane.pretty" if lib == "crane" else FOOTPRINTS / f"{lib}.pretty"
        fp = pcbnew.FootprintLoad(str(folder), name)
        fp.SetFPID(pcbnew.LIB_ID(lib, name))
        fp.SetReference(ref)
        fp.SetValue(value)
        fp.GetField(pcbnew.FIELD_T_DESCRIPTION).SetText(description)
        fp.GetField(pcbnew.FIELD_T_DATASHEET).SetText("")
        fp.SetPath(pcbnew.KIID_PATH("/" + uid))
        board.Add(fp)
        x, y, rot = PLACE[ref]
        fp.SetOrientationDegrees(rot)
        fp.BuildCourtyardCaches()
        c = fp.GetCourtyard(pcbnew.F_CrtYd).BBox().GetCenter()
        fp.Move(at(x, y) - c)
        for pad in fp.Pads():
            net = pins.get((ref, pad.GetNumber()))
            if net:
                pad.SetNet(nets[net])
    return nets


def silkscreen(board):
    """Small part numbers only (they cost nothing); + / - at the battery screw, pin 1 marks come with the footprints.

    @param board Board.  @return None.
    """
    for fp in board.GetFootprints():
        ref, t = fp.GetReference(), fp.Reference()
        t.SetTextSize(pcbnew.VECTOR2I(mm(0.9), mm(0.9)))
        t.SetTextThickness(mm(0.14))
        if ref[0] == "H":
            t.SetVisible(False)
            continue
        x, y, rot = PLACE[ref]
        if ref in REF_AT:
            x, y = REF_AT[ref]
        t.SetPosition(at(x, y))
        t.SetTextAngleDegrees(90 if ref[0] == "R" and rot == 90 else 0)
    for text, x, y in MARKS:
        add_text(board, text, x, y, 1.2)


# reference text position, for parts whose centre is a pad or hidden under the part
REF_AT = {"J17": (15.6, 81.2), "J19": (30, 81.2), "J18": (21.2, 77.2), "J24": (30, 74.9), "C5": (40.4, 71.6),
          "C1": (23.6, 20.8), "C2": (34.8, 20.8), "U7": (50.4, 10), "J15": (46.6, 35.1), "J26": (82, 37.6),
          "J25": (94, 37.6), "J30": (79.4, 28.1), "J31": (88, 28.1), "D1": (104.3, 37.9), "J1": (108.4, 34.8),
          "J3": (108, 59), "J34": (108, 70.5), "J14": (108, 18), "J7": (12.6, 16.5), "J2": (69.75, 33.1)}
MARKS = [("+", 109.3, 44.6), ("-", 109.3, 37.0)]     # battery polarity at J1


def project_rules():
    """Writes the board rules and net classes into the project file, so KiCad checks against them.  @return None."""
    path = OUT / "crane_controller.kicad_pro"
    pro = json.loads(path.read_text(encoding="utf-8"))
    pro.setdefault("board", {}).setdefault("design_settings", {})["rules"] = {
        "min_clearance": router.RULE, "min_track_width": router.TRACK, "min_copper_edge_clearance": 0.5,
        "min_hole_clearance": 0.25, "min_resolved_spokes": 1, "min_hole_to_hole": 0.5, "min_through_hole_diameter": router.VIA_DRILL,
        "min_via_diameter": router.VIA, "min_via_annular_width": 0.2, "min_silk_clearance": 0.0,
        "min_text_height": 0.8, "min_text_thickness": 0.12, "solder_mask_to_copper_clearance": 0.0}
    base = {"clearance": router.RULE, "via_diameter": router.VIA, "via_drill": router.VIA_DRILL, "wire_width": 6,
            "bus_width": 12, "line_style": 0, "pcb_color": "rgba(0, 0, 0, 0.000)",
            "schematic_color": "rgba(0, 0, 0, 0.000)", "diff_pair_gap": 0.3, "diff_pair_width": 0.4,
            "diff_pair_via_gap": 0.3, "microvia_diameter": 0.3, "microvia_drill": 0.1}
    pro["net_settings"] = {
        "classes": [{**base, "name": "Default", "track_width": router.TRACK, "priority": 2147483647},
                    {**base, "name": "Motor_12V", "track_width": 2.0, "priority": 0},
                    {**base, "name": "Supply", "track_width": 0.8, "priority": 1}],
        "meta": {"version": 4}, "net_colors": None, "netclass_assignments": None,
        "netclass_patterns": [{"netclass": "Motor_12V" if w == 2.0 else "Supply", "pattern": n}
                              for n, w in POWER.items()]}
    path.write_text(json.dumps(pro, indent=2) + "\n", encoding="utf-8")


def main():
    """Builds, routes and saves the board.  @return None."""
    comps, pins = netlist()
    board = pcbnew.CreateEmptyBoard()
    outline(board)
    nets = place(board, comps, pins)
    silkscreen(board)
    if "--place" not in sys.argv:
        router.route(board, nets, POWER, ANTENNA, (OX, OY, W, H), SPLIT)
        x0, y0, x1, y1 = ANTENNA
        zone(board, [pcbnew.F_Cu, pcbnew.B_Cu], [(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
    path = OUT / "crane_controller.kicad_pcb"
    pcbnew.SaveBoard(str(path), board, True)
    project_rules()
    print("wrote", path, len(list(board.GetFootprints())), "footprints", len(list(board.GetTracks())), "tracks + vias")
    sys.stdout.flush()
    os._exit(0)                                      # KiCad's Python can crash while closing down


if __name__ == "__main__":
    main()
