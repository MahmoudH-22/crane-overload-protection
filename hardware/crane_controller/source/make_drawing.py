"""Draws ../board-drawing.pdf from ../crane_controller.kicad_pcb: parts, traces and dimensions, 4 A3 pages.

Run with KiCad 10's own Python:  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" make_drawing.py
Only reads the board. Every size is measured from it, none is typed in. Printed to PDF by headless Edge or Chrome.
Pages: 1 parts + traces + dimensions, 2 top traces, 3 bottom traces, 4 table of positions and holes. Scale 2:1.
"""
import html
import os
import shutil
import subprocess
import sys
import tempfile
import time
from collections import Counter
from pathlib import Path

import pcbnew

OUT = Path(__file__).resolve().parent.parent
ONE_SIDE = "one_side" in Path(sys.argv[0]).stem       # make_one_side_pdfs.py draws the one-sided board with this file
BOARD = pcbnew.LoadBoard(str(OUT / ("one_side/crane_controller_1side.kicad_pcb" if ONE_SIDE else
                                    "crane_controller.kicad_pcb")))
PDF = OUT / "board-drawing.pdf"
BROWSERS = [Path(os.environ.get(v, "C:/")) / p for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")
            for p in ("Microsoft/Edge/Application/msedge.exe", "Google/Chrome/Application/chrome.exe")]
S, X0, Y0 = 2.0, 88.0, 52.0                          # page mm per board mm, board corner on the page
TOP, BOTTOM = pcbnew.F_Cu, pcbnew.B_Cu
WIDTHS = {0.4: ("#1f6fb5", "signals"), 0.8: ("#d9480f", "5 V"), 1.0: ("#7b2cbf", "7.5 V to the Nano (VIN)"),
          2.0: ("#c1121f", "12 V battery and motor")}
# label position (board mm) of the parts whose centre must stay readable
LABEL_AT = {"J2": (69.75, 43.4), "J15": (46.6, 35.2), "J24": (30, 75.1), "J30": (79.4, 28.3),
            "J31": (88.4, 28.3), "J25": (94, 37.6), "J26": (82, 37.6), "J17": (15.6, 87), "J19": (30, 87),
            "J18": (13.9, 79.3), "C5": (36, 69), "U7": (52.5, 10), "U6": (58.6, 60), "D1": (104.8, 37),
            "C1": (19.4, 17.4), "C2": (30.6, 17.4)}
SHORT = {"J2": "POWER SWITCH", "J25": "PANEL", "J26": "LCD", "J30": "STOP", "J31": "BUZZER", "U7": "HC-05",
         "U3": "ARDUINO NANO", "J17": "ULTRASONIC"}
SIDE_PINS = {"J1": ("J1  12V IN (battery)", {"2": "\u2212", "1": "+"}), "J3": ("J3  E-STOP", {"2": "RET", "1": "OUT"}),
             "J14": ("J14  TOP LIMIT", {"2": "NC", "1": "COM"}), "J34": ("J34  MOTOR 12V", {"2": "GND", "1": "12V"})}


def edge():
    """@return (left, top, right, bottom) of the board outline's centre line, in KiCad mm."""
    xs, ys = [], []
    for d in BOARD.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            for p in (d.GetStart(), d.GetEnd()):
                xs.append(pcbnew.ToMM(p.x))
                ys.append(pcbnew.ToMM(p.y))
    return min(xs), min(ys), max(xs), max(ys)


EDGE = edge()
W, H = EDGE[2] - EDGE[0], EDGE[3] - EDGE[1]


def pos(p):
    """@param p KiCad point.  @return (x, y) in board mm from the top left corner."""
    return pcbnew.ToMM(p.x) - EDGE[0], pcbnew.ToMM(p.y) - EDGE[1]


def pg(x, y):
    """@param x, y Board mm.  @return Page mm."""
    return X0 + x * S, Y0 + y * S


def num(v):
    """@param v mm.  @return Text with at most 2 decimals."""
    return f"{round(v, 2) + 0:g}"


def path(polys):
    """@param polys KiCad polygon set.  @return SVG path data."""
    d = []
    for i in range(polys.OutlineCount()):
        rings = [polys.Outline(i)] + [polys.Hole(i, k) for k in range(polys.HoleCount(i))]
        for ring in rings:
            pts = [pg(*pos(ring.CPoint(k))) for k in range(ring.PointCount())]
            d.append("M" + "L".join(f"{x:.3f} {y:.3f}" for x, y in pts) + "Z")
    return "".join(d)


def shape(item, layer):
    """@param item Board item.  @param layer Layer.  @return SVG path data of its copper or ink."""
    polys = pcbnew.SHAPE_POLY_SET()
    item.TransformShapeToPolygon(polys, layer, 0, pcbnew.FromMM(0.01), pcbnew.ERROR_INSIDE)
    return path(polys)


def fill(d, colour, opacity=1.0):
    """@param d Path data.  @param colour Fill.  @param opacity 0-1.  @return SVG element."""
    return f'<path d="{d}" fill="{colour}" fill-opacity="{opacity}" fill-rule="evenodd"/>'


def text(x, y, s, size=2.6, anchor="middle", colour="#111", bold=False, turn=0, halo=True):
    """@param x, y Page mm.  @param s Text.  @param size mm.  @param anchor SVG anchor.  @param colour Colour.
    @param bold Bold.  @param turn Degrees.  @param halo White edge.  @return SVG text centred on y."""
    extra = ' stroke="#fff" stroke-width="0.9" paint-order="stroke" stroke-linejoin="round"' if halo else ""
    if bold:
        extra += ' font-weight="700"'
    if turn:
        extra += f' transform="rotate({turn} {x:.2f} {y:.2f})"'
    return (f'<text x="{x:.2f}" y="{y + size * 0.35:.2f}" font-size="{size}" text-anchor="{anchor}" fill="{colour}"'
            f'{extra}>{html.escape(s)}</text>')


def line(x1, y1, x2, y2, colour="#0b7a3b", width=0.25, ends=""):
    """@param x1, y1, x2, y2 Page mm.  @param colour Colour.  @param width mm.  @param ends Extra attributes.
    @return SVG line."""
    return (f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{colour}" '
            f'stroke-width="{width}" {ends}/>')


def dim(a, b, at, vertical=False, start=(0, 0), note=""):
    """Dimension between two board positions.

    @param a, b Board mm along the measured direction.  @param at Page mm of the dimension line on the other axis.
    @param vertical True for a height.  @param start Page mm where each extension line starts.  @param note Added text.
    @return SVG.
    """
    base = Y0 if vertical else X0
    p, q, out = base + a * S, base + b * S, []
    label = num(b - a) + note
    arrows = 'marker-start="url(#a)" marker-end="url(#a)"'
    for v, s in ((p, start[0]), (q, start[1])):
        over = at + (1.5 if at > s else -1.5)
        out.append(line(s, v, over, v, width=0.13) if vertical else line(v, s, v, over, width=0.13))
    out.append(line(at, p, at, q, ends=arrows) if vertical else line(p, at, q, at, ends=arrows))
    m, small = (p + q) / 2, q - p < 11
    if vertical:
        out.append(text(at - 2.2, m, label, 3, colour="#0b7a3b", bold=True, turn=0 if small else -90,
                        anchor="end" if small else "middle"))
    else:
        out.append(text(m, at - 2.2, label, 3, colour="#0b7a3b", bold=True))
    return "".join(out)


def pads():
    """@return {ref: {pad number: (x, y)}} in board mm."""
    return {f.GetReference(): {p.GetNumber() or "1": pos(p.GetPosition()) for p in f.Pads()}
            for f in BOARD.GetFootprints()}


def outline():
    """@return SVG of the board edge."""
    out = []
    for d in BOARD.GetDrawings():
        if d.GetLayer() == pcbnew.Edge_Cuts:
            out.append(shape(d, pcbnew.Edge_Cuts))
    return fill("".join(out), "#111")


def parts(colour):
    """@param colour Ink.  @return SVG of the part outlines (the board's white print, without its text)."""
    d = [shape(g, pcbnew.F_SilkS) for f in BOARD.GetFootprints() for g in f.GraphicalItems()
         if g.GetLayer() == pcbnew.F_SilkS and g.GetClass() == "PCB_SHAPE"]
    return "".join(fill(p, colour) for p in d)


def holes(layer, colour):
    """@param layer Copper layer.  @param colour Pad colour.  @return SVG of pads, vias and their holes."""
    ring, drill = [], []
    for p in BOARD.GetPads():
        if p.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH:
            ring.append(shape(p, layer))
        drill.append((*pg(*pos(p.GetPosition())), pcbnew.ToMM(p.GetDrillSize().x) * S / 2))
    for t in BOARD.GetTracks():
        if t.Type() == pcbnew.PCB_VIA_T:
            ring.append(shape(t, layer))
            drill.append((*pg(*pos(t.GetPosition())), pcbnew.ToMM(t.GetDrillValue()) * S / 2))
    return "".join(fill(d, colour) for d in ring) + "".join(
        f'<circle cx="{x:.2f}" cy="{y:.2f}" r="{r:.2f}" fill="#fff" stroke="#555" stroke-width="0.1"/>'
        for x, y, r in drill)


def tracks(layer, colour=None, opacity=1.0, gnd="#2e9e5b"):
    """@param layer Copper layer.  @param colour One colour, or None for a colour per width.  @param opacity 0-1.
    @param gnd Colour of the GND traces.  @return SVG of the traces."""
    groups = {}
    for t in BOARD.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == layer:
            ink = gnd if t.GetNetname() == "GND" else colour or WIDTHS[round(pcbnew.ToMM(t.GetWidth()), 2)][0]
            groups.setdefault(ink, []).append(shape(t, layer))
    return "".join(f'<g opacity="{opacity}">' + "".join(fill(d, ink) for d in groups[ink]) + "</g>" for ink in groups)


def labels(values, colour="#111"):
    """@param values True to add what each part is.  @param colour Text colour.  @return SVG part names."""
    out, at = [], pads()
    for f in BOARD.GetFootprints():
        ref = f.GetReference()
        if ref[0] == "H" or ref in SIDE_PINS or ref == "J7":
            continue
        pts = list(at[ref].values())
        x = (min(p[0] for p in pts) + max(p[0] for p in pts)) / 2
        y = (min(p[1] for p in pts) + max(p[1] for p in pts)) / 2
        tall = ref[0] == "R" and max(p[1] for p in pts) - min(p[1] for p in pts) > 5
        x, y = LABEL_AT.get(ref, (x, y))
        what = f.GetValue().split(",")[0].split(" (")[0].replace(" k\u03a9", "k").replace(" \u03a9", "R")
        what = SHORT.get(ref, what)
        big = ref in ("U3", "U6")
        px, py = pg(x, y)
        if values and (ref[0] in "UCD" and ref != "U7"):
            gap = 2.6 if big else 1.4
            size = 3.8 if big else 2.3
            out.append(text(px, py - gap, ref, size, bold=True, colour=colour))
            out.append(text(px, py + gap, what, size * 0.85, colour=colour))
        else:
            out.append(text(px, py, f"{ref} {what}" if values else ref, 2.4, bold=True, colour=colour,
                            turn=-90 if tall else 0))
    for ref, (name, pins) in SIDE_PINS.items():
        ys = [at[ref][n][1] for n in pins]
        px = pg(W, 0)[0] + 2.5
        out.append(text(px, pg(0, sum(ys) / 2)[1], name, 2.7, "start", colour, True))
        out += [text(px, pg(0, at[ref][n][1])[1], s, 2.7, "start", colour) for n, s in pins.items()]
    px = X0 - 2.5
    out.append(text(px, pg(0, at["J7"]["1"][1] - 3.6)[1], "J7  LOAD CELL", 2.7, "end", colour, True))
    out += [text(px, pg(0, at["J7"][n][1])[1], s, 2.7, "end", colour)
            for n, s in zip("1234", ("E+", "E\u2212", "S\u2212", "S+"))]
    return "".join(out)


def dimensions():
    """@return SVG of every dimension of page 1."""
    p, out = pads(), []
    left, top, right, bottom = X0, Y0, X0 + W * S, Y0 + H * S
    h = {k: v["1"] for k, v in p.items() if k[0] == "H"}

    def mid(ref, axis):
        """@param ref Part.  @param axis 0 x, 1 y.  @return Middle of its pins."""
        v = [q[axis] for q in p[ref].values()]
        return (min(v) + max(v)) / 2

    def px(x):
        """@param x Board mm.  @return Page mm."""
        return X0 + x * S

    def py(y):
        """@param y Board mm.  @return Page mm."""
        return Y0 + y * S

    # above and left: outline and corner holes
    out += [dim(0, W, top - 24, start=(top, top)),
            dim(0, h["H1"][0], top - 13, start=(top, py(h["H1"][1]))),
            dim(h["H1"][0], h["H2"][0], top - 13, start=(py(h["H1"][1]), py(h["H2"][1]))),
            dim(h["H2"][0], W, top - 13, start=(py(h["H2"][1]), top))]
    out += [dim(0, H, left - 62, True, (left, left)),
            dim(0, h["H1"][1], left - 50, True, (left, px(h["H1"][0]))),
            dim(h["H1"][1], h["H3"][1], left - 50, True, (px(h["H1"][0]), px(h["H3"][0]))),
            dim(h["H3"][1], H, left - 50, True, (px(h["H3"][0]), left)),
            dim(0, mid("J7", 1), left - 38, True, (left, left)),
            dim(0, mid("U3", 1), left - 29, True, (left, left))]
    out.append(text(left - 24, py(mid("U3", 1)) + 3.2, "USB", 2.7, "start", "#0b7a3b"))
    # below: module pins and L298N holes
    out += [dim(0, p["U6"]["4"][0], bottom + 10, start=(bottom, py(p["U6"]["4"][1]))),
            dim(p["U6"]["4"][0], p["U6"]["3"][0], bottom + 10, start=(py(p["U6"]["4"][1]), py(p["U6"]["3"][1]))),
            dim(0, h["H7"][0], bottom + 20, start=(bottom, py(h["H7"][1]))),
            dim(h["H7"][0], h["H8"][0], bottom + 20, start=(py(h["H7"][1]), py(h["H8"][1]))),
            dim(h["H8"][0], W, bottom + 20, start=(py(h["H8"][1]), bottom))]
    # right: battery-side terminals and L298N holes
    out += [dim(0, mid(r, 1), right + d, True, (right + 33, right + 33))
            for r, d in (("J1", 42), ("J3", 51), ("J34", 60))]
    out += [dim(0, h["H6"][1], right + 69, True, (right, px(h["H6"][0]))),
            dim(h["H6"][1], h["H8"][1], right + 69, True, (px(h["H6"][0]), px(h["H8"][0])))]
    # inside: pin spacings to compare with the real modules
    out += [dim(p["U6"]["2"][1], p["U6"]["4"][1], px(p["U6"]["2"][0] + 4.6), True,
                (px(p["U6"]["2"][0]), px(p["U6"]["4"][0]))),
            dim(p["U3"]["1"][1], p["U3"]["30"][1], px(p["U3"]["1"][0] - 4.2), True,
                (px(p["U3"]["1"][0]), px(p["U3"]["30"][0])))]
    keep = next(z for z in BOARD.Zones() if z.GetIsRuleArea())
    box = keep.GetBoundingBox()
    (a, b), (c, d) = pos(box.GetOrigin()), pos(box.GetEnd())
    out.append(f'<rect x="{px(a):.2f}" y="{py(b):.2f}" width="{(c - a) * S:.2f}" height="{(d - b) * S:.2f}" '
               'fill="none" stroke="#888" stroke-width="0.3" stroke-dasharray="1.5 1"/>')
    for i, s in enumerate(("HC-05 antenna:", "no copper", f"{num(c - a)} \u00d7 {num(d - b)}")):
        out.append(text(px((a + c) / 2), py((b + d) / 2) + (i - 1) * 4, s, 2.5, colour="#555"))
    for ref, dx in (("H1", 1), ("H5", 1)):
        size = next(pcbnew.ToMM(q.GetDrillSize().x) for f in BOARD.GetFootprints() if f.GetReference() == ref
                    for q in f.Pads())
        what = "board screws M3" if ref == "H1" else "L298N screws M3"
        x, y = px(h[ref][0]) + 8, py(h[ref][1])
        out.append(line(px(h[ref][0]) + size, y, x, y))
        out.append(text(x + 1, y, f"4 \u00d7 \u00d8{num(size)} {what}", 2.7, "start", "#0b7a3b", True))
    corner = next(d for d in BOARD.GetDrawings() if d.GetLayer() == pcbnew.Edge_Cuts
                  and d.GetShape() == pcbnew.SHAPE_T_ARC)
    out.append(text(right + 2, top - 3, f"4 corners R{num(pcbnew.ToMM(corner.GetRadius()))}", 2.7, "start", "#0b7a3b",
                    True))
    return "".join(out)


def page(number, title, body, notes):
    """@param number Page.  @param title Title.  @param body SVG.  @param notes Lines (colour or None, text).
    @return One A3 page."""
    out = [text(12, 12, title, 6, "start", bold=True, halo=False),
           text(408, 12, f"Crane controller board   \u00b7   page {number} of 4", 3.2, "end", halo=False)]
    for i, (colour, s) in enumerate(notes):
        x, y = 12 + (i // 3) * 134, 270 + (i % 3) * 7
        if colour:
            out.append(f'<rect x="{x}" y="{y - 1.6}" width="9" height="3.2" fill="{colour}"/>')
        out.append(text(x + (12 if colour else 0), y, s, 3.2, "start", halo=False))
    return ('<svg viewBox="0 0 420 297"><defs><marker id="a" viewBox="0 0 10 10" refX="10" refY="5" markerWidth="8" '
            'markerHeight="8" orient="auto-start-reverse"><path d="M0 2L10 5L0 8Z" fill="#0b7a3b"/></marker></defs>'
            + body + "".join(out) + "</svg>")


def tables():
    """@return SVG of page 4: position of every part and hole."""
    out, rows = [], []
    refs = sorted(BOARD.GetFootprints(), key=lambda f: (f.GetReference().rstrip("0123456789"),
                                                        int("".join(filter(str.isdigit, f.GetReference())))))
    for f in refs:
        pts = [pos(p.GetPosition()) for p in f.Pads()]
        x, y = ((min(p[i] for p in pts) + max(p[i] for p in pts)) / 2 for i in (0, 1))
        rows.append((f.GetReference(), f.GetValue(), num(x), num(y), str(len(pts)),
                     "/".join(sorted({num(pcbnew.ToMM(p.GetDrillSize().x)) for p in f.Pads()}))))
    half = (len(rows) + 1) // 2
    for col, part in enumerate((rows[:half], rows[half:])):
        x = 12 + col * 200
        cols = (0, 16, 112, 132, 150, 166)
        for i, row in enumerate([("Part", "What it is", "x (mm)", "y (mm)", "Pins", "Hole \u00d8 (mm)"), *part]):
            y = 32 + i * 6.6
            if i % 2:
                out.append(f'<rect x="{x - 2}" y="{y - 3.3}" width="194" height="6.6" fill="#f1f4ef"/>')
            out += [text(x + c, y, s, 3.3, "start", bold=not i or not k, halo=False)
                    for k, (c, s) in enumerate(zip(cols, row))]
    drill = Counter(num(pcbnew.ToMM(p.GetDrillSize().x)) for p in BOARD.GetPads())
    vias = [t for t in BOARD.GetTracks() if t.Type() == pcbnew.PCB_VIA_T]
    drill[num(pcbnew.ToMM(vias[0].GetDrillValue()))] += len(vias)
    y = 32 + (half + 2) * 6.6
    out.append(text(12, y, f"All holes ({sum(drill.values())}):  " + ",  ".join(
        f"{n} \u00d7 \u00d8{d}" for d, n in sorted(drill.items(), key=lambda k: float(k[0]))), 3.6, "start", bold=True,
                    halo=False))
    return "".join(out)


def pages():
    """@return The 4 pages as SVG."""
    thick = num(pcbnew.ToMM(BOARD.GetDesignSettings().GetBoardThickness()))
    size = f"{num(W)} \u00d7 {num(H)} mm, {thick} mm thick, 2 layers"
    seen = "Seen from the top, like page 1 (so not mirrored)."

    def widths(layer):
        """@param layer Copper layer.  @return Legend lines of the trace widths used on it."""
        used = {round(pcbnew.ToMM(t.GetWidth()), 2) for t in BOARD.GetTracks()
                if t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == layer and t.GetNetname() != "GND"}
        return [(WIDTHS[w][0], f"{num(w)} mm wide: {WIDTHS[w][1]}") for w in sorted(used)]

    one = (tracks(BOTTOM, "#2f7fd1", 0.45, "#0d7a5f") + tracks(TOP, "#d62828", 0.45, "#3aa81f") + holes(TOP, "#d9b44a")
           + parts("#333") + outline() + labels(True) + dimensions())
    return [
        page(1, "Parts, traces and dimensions", one, [
            (None, f"Board: {size}."), (None, "All dimensions in mm. Drawn 2:1 on A3."),
            (None, "Terminal and USB dimensions go to the centre of the part."), ("#e68080", "traces on the top side"),
            ("#8fbce8", "traces on the bottom side"), ("#7fbf6f", "GND traces (light: top side, dark: bottom side)"),
            ("#d9b44a", "pads and vias"), ("#0b7a3b", "dimensions")]),
        *(page(n, f"{name} traces", tracks(la) + holes(la, "#d9b44a") + parts("#9a9a9a") + outline()
               + labels(False, "#444"), [*widths(la), ("#2e9e5b", "GND: 0.8 to 2 mm wide"),
                                         ("#d9b44a", "pads and vias"), (None, "Grey outlines: parts on the top side."),
                                         (None, seen)])
          for n, name, la in ((2, "Top side", TOP), (3, "Bottom side", BOTTOM))),
        page(4, "Positions and holes", tables(), [
            (None, "x is measured from the left edge, y from the top edge, to the middle of the part's pins.")])]


def to_pdf(svgs, width, height, out):
    """Prints SVG pages to a PDF at true size.

    @param svgs SVG texts.  @param width, height Page mm.  @param out PDF path.  @return None.
    """
    style = (f"@page{{size:{width}mm {height}mm;margin:0}}body{{margin:0;font-family:'Segoe UI',Arial,sans-serif}}"
             f"svg{{display:block;width:{width}mm;height:{height - 0.1}mm;break-after:page}}"
             "svg:last-child{break-after:auto}")
    browser = next(b for b in BROWSERS if b.exists())
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as d:
        src, made = Path(d) / "drawing.html", Path(d) / "drawing.pdf"  # the browser may not write to other drives
        head = '<!doctype html><meta charset="utf-8"><title>Crane controller board</title>'
        src.write_text(f"{head}<style>{style}</style>" + "".join(svgs), encoding="utf-8")
        subprocess.run([str(browser), "--headless=new", "--disable-gpu", f"--user-data-dir={d}/profile",
                        "--no-pdf-header-footer", f"--print-to-pdf={made}", src.as_uri()], check=True, timeout=90,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):                         # it can return before the file is complete
            if made.exists() and made.read_bytes().rstrip().endswith(b"%%EOF"):
                break
            time.sleep(0.2)
        shutil.copyfile(made, out)
    print(out.name, out.stat().st_size // 1024, "KB")


def main():
    """Writes the PDF.  @return None."""
    used = {round(pcbnew.ToMM(t.GetWidth()), 2) for t in BOARD.GetTracks()
            if t.Type() != pcbnew.PCB_VIA_T and t.GetNetname() != "GND"}
    assert used <= set(WIDTHS), f"trace width without a colour: {used - set(WIDTHS)}"
    to_pdf(pages(), 420, 297, PDF)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
