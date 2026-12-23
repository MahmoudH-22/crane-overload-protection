"""Writes the PDFs of the one-sided board (../one_side/), measured from crane_controller_1side.kicad_pcb.

Run with KiCad 10's own Python:  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" make_one_side_pdfs.py
copper-side.pdf: A4, real size, black copper seen from the copper side, for the workshop.
parts-and-jumpers.pdf: A3, 2:1, parts side with pin names and numbered wire jumpers, then the jumper and hole lists.
"""
import math
import os
import sys

import pcbnew

import make_drawing as md
import make_tracks as mt

FOLDER = md.OUT / "one_side"
NAMES = {"+12V": "12V", "+12V_MOT": "12V", "+5V": "5V", "BAT_IN": "+", "FUSED": "A", "ENA_D5": "ENA",
         "IN1_SW": "IN1", "IN2_D2": "IN2", "IN1_D3": "COM", "TRIG_D4": "TRIG", "ECHO_D11": "ECHO", "ENCA_D7": "A",
         "ENCB_D10": "B", "IR_A2": "OUT", "BUZZ_D6": "D6", "STOP_D12": "D12", "LC_S-": "S\u2212", "LC_S+": "S+",
         "BT_RXD_3V3": "RXD",
         "BT_RX_D8": "TXD"}
PIN_NAMES = {"J1.2": "\u2212", "J2.2": "B", "J3.1": "OUT", "J3.2": "RET", "J14.2": "NC",
             "J7.1": "E+", "J7.2": "E\u2212"}
EDGE_PARTS = ("J1", "J3", "J34")
WHAT = {**md.SHORT, "J1": "12V IN (battery)", "J7": "LOAD CELL", "J3": "E-STOP", "J34": "MOTOR 12V"}


def jumpers():
    """@return [(net, (x0, y0), (x1, y1))] of the wire jumpers in board mm, from top to bottom."""
    out = []
    for t in md.BOARD.GetTracks():
        if t.Type() != pcbnew.PCB_VIA_T and t.GetLayer() == md.TOP:
            a, b = sorted((md.pos(t.GetStart()), md.pos(t.GetEnd())))
            out.append((t.GetNetname().lstrip("/"), a, b))
    return sorted(out, key=lambda j: (round(j[1][1]), j[1][0]))


def pin_names(skip=()):
    """@param skip Parts left out.  @return SVG with the name of every connector pin, beside or below the pin."""
    out = []
    for f in md.BOARD.GetFootprints():
        ref = f.GetReference()
        if ref[0] != "J" and ref != "U7" or ref in skip:
            continue
        pads = [(p.GetNumber(), p.GetNetname().lstrip("/"), *md.pg(*md.pos(p.GetPosition()))) for p in f.Pads()]
        x0, _, x1, _ = box(f)
        for number, net, x, y in pads:
            s = PIN_NAMES.get(f"{ref}.{number}", NAMES.get(net, "" if net.startswith("unconnected") else net))
            if ref == "J7":
                out.append(md.text(md.X0 - 2.5, y, s, 2.7, "end", "#0b5fa5", True))
            elif ref in EDGE_PARTS:
                out.append(md.text(md.pg(md.W, 0)[0] + 2.5, y, s, 2.7, "start", "#0b5fa5", True))
            elif abs(pads[0][2] - pads[-1][2]) < 1:
                out.append(md.text(x1 + 0.4, y, s, 2.2, "start", "#0b5fa5", True))
            else:
                out.append(md.text(x, y + (4 if ref in ("J2", "J14") else 3.3), s, 1.9, colour="#0b5fa5", bold=True))
    return "".join(out)


def box(f):
    """@param f Footprint.  @return (left, top, right, bottom) of its outline in page mm."""
    b = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
    return *md.pg(*md.pos(b.GetOrigin())), *md.pg(*md.pos(b.GetEnd()))


def part_names():
    """@return SVG with each part's number and what it is."""
    out = []
    for f in md.BOARD.GetFootprints():
        ref = f.GetReference()
        if ref[0] == "H":
            continue
        x0, y0, x1, y1 = box(f)
        what = f.GetValue().split(",")[0].split(" (")[0].replace(" k\u03a9", "k").replace(" \u03a9", "R")
        what = WHAT.get(ref, what)
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        one = f"{ref} {what}"
        if ref == "J7":
            out.append(md.text(md.X0 - 2.5, y0 - 1, one, 2.7, "end", bold=True))
        elif ref in EDGE_PARTS:
            out.append(md.text(md.pg(md.W, 0)[0] + 2.5, y, one, 2.7, "start", bold=True))
        elif ref == "U3":
            out.append(md.text(x, y + 1.6, one, 3.4, bold=True))
        elif ref == "U6":
            out += [md.text(x, y - 15, ref, 4, bold=True), md.text(x, y - 9, what, 3.4)]
        elif ref in ("J24", "J25", "J26", "J31"):                                     # room on the right of the row
            out.append(md.text(x1 + 0.6, y, one, 2.3, "start", bold=True))
        elif ref in ("J2", "J14"):
            out.append(md.text(x, y1 - 3, one, 2.3, bold=True))
        elif ref == "J17":
            out.append(md.text(x, y0 + 2.6, one, 2.3, bold=True))
        elif ref in ("J15", "J30"):
            out.append(md.text(x, y0 - 1.8, one, 2.3, bold=True))
        elif ref in ("J18", "J19", "U7"):
            out.append(md.text(x0 - 1.6, y, one, 2.3, bold=True, turn=-90))
        elif ref == "D1":
            out.append(md.text(x, y1 + 1, one, 2.3, bold=True))
        elif ref[0] == "R" or ref == "U2":
            out.append(md.text(x, y, one, 2.4, bold=True, turn=-90 if y1 - y0 > x1 - x0 or ref == "U2" else 0))
        else:
            out += [md.text(x, y - 1.4, ref, 2.4, bold=True), md.text(x, y + 1.4, what, 2.1)]
    return "".join(out)


def parts_page(wires):
    """@param wires jumpers().  @return A3 page: parts side with jumpers, tracks below in light colour."""
    top = []
    thick = ", ".join(f"W{i}" for i, (net, a, b) in enumerate(wires, 1) if net in ("BAT_IN", "+12V", "+12V_MOT")
                      or net == "GND" and any(x > 95 for x, _ in (a, b)))
    for i, (_, a, b) in enumerate(wires, 1):
        (xa, ya), (xb, yb) = md.pg(*a), md.pg(*b)
        top.append(md.line(xa, ya, xb, yb, "#c1121f", 1.1, 'stroke-linecap="round"'))
        top.append(md.text((xa + xb) / 2, (ya + yb) / 2, f"W{i}", 2.4, colour="#c1121f", bold=True))
    body = (md.tracks(md.BOTTOM, "#b9c7d3", gnd="#b9c7d3") + md.holes(md.BOTTOM, "#d9b44a") + md.parts("#333")
            + md.outline()
            + part_names() + pin_names() + "".join(top))
    return md.page(1, "Parts side: parts and wire jumpers", body, [
        ("#c1121f", f"{len(wires)} wire jumpers W1 to W{len(wires)}: solder these first"),
        ("#b9c7d3", "tracks on the other side (seen through the board)"), ("#d9b44a", "pads"),
        ("#0b5fa5", "pin names"), (None, f"Use insulated wire. 0.8 mm copper for {thick}, 0.6 mm for the rest."),
        (None, "Drawn 2:1 on A3. The board is 120 \u00d7 90 mm.")]).replace("of 4", "of 3")


def jumper_page(wires):
    """@param wires jumpers().  @return A3 page with the list of jumpers."""
    out = []
    head = ("Jumper", "Joins", "From x, y (mm)", "To x, y (mm)", "Length (mm)")
    rows = [head] + [(f"W{i}", net, f"{md.num(a[0])}, {md.num(a[1])}", f"{md.num(b[0])}, {md.num(b[1])}",
                      md.num(math.dist(a, b))) for i, (net, a, b) in enumerate(wires, 1)]
    for i, row in enumerate(rows):
        for x, s in zip((12, 40, 100, 160, 220), row):
            out.append(md.text(x, 34 + i * 7.2, s, 3.6, "start", bold=not i or x == 12, halo=False))
    return md.page(2, "Wire jumpers", "".join(out), [
        (None, "x from the left edge, y from the top edge, seen from the parts side.")]).replace("of 4", "of 3")


def main():
    """Writes both PDFs.  @return None."""
    wires = jumpers()
    big = [parts_page(wires), jumper_page(wires), md.page(3, "Positions and holes", md.tables(), [
        (None, "x is measured from the left edge, y from the top edge, to the middle of the part's pins."),
        (None, "The 0.9 mm holes are for the wire jumpers.")]).replace("of 4", "of 3")]
    md.to_pdf(big, 420, 297, FOLDER / "parts-and-jumpers.pdf")
    md.S, md.X0, md.Y0 = 1.0, (mt.PAGE_W - md.W) / 2, (mt.PAGE_H - md.H) / 2
    md.to_pdf([mt.page(md.BOTTOM, "COPPER SIDE", True)], mt.PAGE_W, mt.PAGE_H, FOLDER / "copper-side.pdf")
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
