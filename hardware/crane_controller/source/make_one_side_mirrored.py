"""Writes ../one_side/mirrored-board.pdf: how to build the one-sided board that was etched mirrored (23-12-2026).

Run with KiCad 10's own Python:  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" make_one_side_mirrored.py
The copper of that board is the mirror image of copper-side.pdf. Page 1 shows its bare side (USB left, battery right),
page 2 its copper side as in the photo, page 3 the steps and the tests, page 4 the parts to buy. Everything is measured from the board file.
"""
import os
import sys

import pcbnew

import make_drawing as md
import make_one_side_pdfs as mo

PDF = md.OUT / "one_side" / "mirrored-board.pdf"
BLUE, RED, GREEN = "#0b5fa5", "#c1121f", "#0b7a3b"
NANO = ("TX RX RST GND D2 D3 D4 D5 D6 D7 D8 D9 D10 D11 D12 D13 3V3 REF A0 A1 A2 A3 A4 A5 A6 A7 5V RST GND VIN").split()
CHIPS = {"U1": ("AD620AN", ["RG", "\u2212IN", "+IN", "\u2212VS", "REF", "OUT", "+VS", "RG"]),
         "U2": ("LM358", ["OUT", "\u2212IN", "+IN", "GND", "+IN", "\u2212IN", "OUT", "V+"])}
MODULE = {"+12V": "IN+", "/VIN_7V5": "OUT+"}         # LM2596 holes by net; the GND ones by their neighbour
HC05 = ("STATE", "RXD", "TXD", "GND", "VCC", "EN")


def view(copper):
    """Turns every drawing function to the mirrored board.  @param copper True: copper side, False: bare side.
    @return None."""
    md.pg = lambda x, y: (md.X0 + (md.W - x if copper else x) * md.S, md.Y0 + (md.H - y) * md.S)


def box(f):
    """@param f Footprint.  @return (left, top, right, bottom) of its outline in page mm, in this view."""
    b = f.GetCourtyard(pcbnew.F_CrtYd).BBox()
    (xa, ya), (xb, yb) = md.pg(*md.pos(b.GetOrigin())), md.pg(*md.pos(b.GetEnd()))
    return min(xa, xb), min(ya, yb), max(xa, xb), max(ya, yb)


def pads(f):
    """@param f Footprint.  @return [(number, net, x, y)] in page mm."""
    return [(p.GetNumber(), p.GetNetname(), *md.pg(*md.pos(p.GetPosition()))) for p in f.Pads()]


def special_names(f):
    """Pin names of the parts that are mounted in another way.  @param f Footprint.  @return SVG."""
    ref, out = f.GetReference(), []
    pins = pads(f)
    middle = sum(p[3] for p in pins) / len(pins)
    for number, net, x, y in pins:
        side = 1 if y > middle else -1
        if ref == "U3":
            out.append(md.text(x, y + side * 3, NANO[int(number) - 1], 1.9, colour=BLUE, bold=True))
        elif ref == "U6":
            near = min((p for p in pins if p[1] in MODULE), key=lambda p: abs(p[3] - y))
            s = MODULE.get(net, MODULE[near[1]].replace("+", "\u2212"))
            out.append(md.text(x, y - side * 4.2, s, 2.8, colour=BLUE, bold=True))
        elif ref == "D1":
            out.append(md.text(x, y - 5, "band" if number == "1" else "no band", 2, colour=BLUE, bold=True))
        elif ref == "C5" and number == "1":
            out.append(md.text(x - 6.4, y, "+", 3.6, colour=BLUE, bold=True))
        elif ref == "U7":
            out.append(md.text(x + 4, y, HC05[int(number) - 1], 2.2, "start", BLUE, True))
    return "".join(out)


def part_names():
    """@return make_one_side_pdfs' part names, with a note on the parts that are mounted in another way."""
    svg = mo.part_names()
    for old, new in ((">AD620AN<", ">other side!<"), (">U2 LM358<", ">U2 other side!<"), (">10 \u00b5F 16 V<", "><"),
                     (">U3 ARDUINO NANO<", "><"), (">LM2596 module<", ">LM2596: by 4 wires<")):
        assert svg.count(old) == 1, old
        svg = svg.replace(old, new)
    x0, y0, x1, y1 = next(box(f) for f in md.BOARD.GetFootprints() if f.GetReference() == "U3")
    return svg + md.text(x0 + 33, (y0 + y1) / 2 - 4.5, "U3 NANO, UPSIDE DOWN", 3, bold=True)


def bare_page(wires):
    """@param wires jumpers().  @return Page 1: the side without copper."""
    view(False)
    top = []
    for i, (_, a, b) in enumerate(wires, 1):
        (xa, ya), (xb, yb) = md.pg(*a), md.pg(*b)
        top.append(md.line(xa, ya, xb, yb, RED, 1.1, 'stroke-linecap="round"'))
        top.append(md.text((xa + xb) / 2, (ya + yb) / 2, f"W{i}", 2.4, colour=RED, bold=True))
    feet = md.BOARD.GetFootprints()
    body = (md.tracks(md.BOTTOM, "#b9c7d3", gnd="#b9c7d3") + md.holes(md.BOTTOM, "#d9b44a") + md.parts("#333")
            + md.outline() + part_names() + mo.pin_names(skip=("U7",)) + "".join(map(special_names, feet)) + "".join(top))
    return md.page(1, "MIRRORED BOARD: side WITHOUT copper (parts and wire jumpers)", body, [
        (RED, "wire jumpers W1 to W23: solder these first"), ("#b9c7d3", "tracks on the other side"),
        (BLUE, "pin names: always follow these, not the old drawing"),
        (None, "U1 and U2 do NOT go on this side: see page 2."),
        (None, "U3 (Nano): upside down. U6 (LM2596): 4 short wires."),
        (None, "W4, W8, W12, W20: 0.8 mm copper, the rest 0.6 mm."),
        (None, "Drawn 2:1. USB on the left, battery on the right.")])


def copper_page():
    """@return Page 2: the copper side with the two chips."""
    view(True)
    out = []
    for f in md.BOARD.GetFootprints():
        ref, (x0, y0, x1, y1) = f.GetReference(), box(f)
        x, y = (x0 + x1) / 2, (y0 + y1) / 2
        if ref in CHIPS:
            pins = pads(f)
            name, labels = CHIPS[ref]
            xs, ys = [p[2] for p in pins], [p[3] for p in pins]
            one, eight = pins[0], pins[7]
            across = abs(one[2] - eight[2]) > 1      # pins 1 and 8 side by side: the chip stands upright
            grow = (-2.4, 1.9) if across else (1.9, -2.4)
            left, upper = min(xs) - grow[0], min(ys) - grow[1]
            wide, high = max(xs) + grow[0] - left, max(ys) + grow[1] - upper
            out.append(f'<rect x="{left:.2f}" y="{upper:.2f}" width="{wide:.2f}" height="{high:.2f}" fill="#222"/>')
            nx, ny = (one[2] + eight[2]) / 2, (one[3] + eight[3]) / 2
            nx, ny = (nx, upper if ny < y else upper + high) if across else (left if nx < x else left + wide, ny)
            out.append(f'<circle cx="{nx:.2f}" cy="{ny:.2f}" r="1.6" fill="#fff" stroke="#222" stroke-width="0.3"/>')
            turn = -90 if across else 0
            out.append(md.text(x, y, f"{ref} {name}", 2.6, colour="#fff", bold=True, turn=turn, halo=False))
            for (number, _, px, py), s in zip(pins, labels):
                if across:
                    out.append(md.text(px + (3 if px > x else -3), py, f"{number} {s}", 2,
                                       "start" if px > x else "end", RED if number == "1" else BLUE, True))
                else:
                    out.append(md.text(px, py + (3.4 if py > y else -3.4), number, 2.6,
                                       colour=RED if number == "1" else BLUE, bold=True))
        elif ref in ("J1", "J3", "J34", "J14", "J2", "J7", "U7", "U6", "U3"):
            x, y = x - 9 * (ref == "U7"), y + 6 * (ref == "J2")
            out.append(md.text(x, y, f"{ref} {mo.WHAT.get(ref, md.SHORT.get(ref, 'LM2596' if ref == 'U6' else ''))}",
                               2.4, colour="#666", bold=True))
    body = (md.tracks(md.BOTTOM, "#d8a27c", gnd="#d8a27c") + md.holes(md.BOTTOM, "#c98a5e") + md.outline()
            + "".join(out))
    return md.page(2, "MIRRORED BOARD: COPPER side (solder U1 and U2 here)", body, [
        (None, "First compare this page with your board: the copper must look exactly like this."),
        (None, "The 4 thin circles (L298N screws) are at the TOP left."),
        (None, "If they are at the bottom left, STOP: your board is not mirrored."),
        (None, "U1 and U2 sit on the copper, half-moon as drawn, pin 1 in red."),
        (None, "Grey names: parts on the other side."),
        (None, "Seen with the copper facing you.")])


STEPS = [
    ("Before soldering", [
        "Compare page 2 with your board. Write + and \u2212 next to J1, and 12V and GND next to J34, with a marker.",
        "Check with a multimeter (beep) that no two neighbouring tracks touch and that no thin track is broken."]),
    ("Parts on the side WITHOUT copper (page 1), soldered on the copper side", [
        "1.  The 23 wire jumpers W1 to W23, with insulated wire. Beep each one from end to end.",
        "2.  Resistors, C1, C2, C3 (any way round). D1: band as marked. C5: + as marked.",
        "3.  Sockets for the Nano (2 \u00d7 15) and the HC-05 (1 \u00d7 6), then pin headers, white "
         "connectors, terminals and fuse clips.",
        "     J2 and J14: turn the terminal so its wire openings are at the arrow side drawn on page 1.",
        "4.  LM2596: fix it on the board with insulating foam tape. Short wires from its corners to IN+, "
         "IN\u2212 and OUT\u2212 (OUT+ later, step c).",
        "     The wires cross, because the module can't be mirrored. Follow the names, not the positions."]),
    ("Chips on the COPPER side (page 2), soldered on the copper side", [
        "5.  U1 (AD620) and U2 (LM358): put the legs in the holes from the COPPER side and solder them "
         "there, quickly.",
        "     The half-moon must be as drawn. They need about 5 mm under the board: use the printed 10 mm spacers."]),
    ("Arduino Nano and HC-05", [
        "6.  Nano: solder its pins so they stick out of the side with the chip and the USB socket. Plug "
         "it in upside down, USB at the board edge.",
        "     Check two corners: the Nano's VIN must be in the hole marked VIN, and TX in the hole marked TX.",
        "     If its pins are already soldered the normal way, it does not fit: use one without soldered "
         "pins, or join pin by pin with wires, by name.",
        "     Leave its small 2 \u00d7 3 pin strip off: it could touch the wire jumpers below.",
        "7.  HC-05: turn it so its VCC is in the hole marked VCC."]),
    ("Test BEFORE plugging in the Nano, HC-05, sensors and L298N", [
        "a.  No beep between J1 + and J1 \u2212, and none between 5V and GND at the Nano socket.",
        "b.  Connect the power switch to J2 and the battery (+ to J1 +), switch on, set the LM2596 to "
         "7.5 V at its OUT+ and OUT\u2212 corners.",
        "c.  Switch off, solder the OUT+ wire, switch on: 7.5 V between VIN and GND at the Nano socket.",
        "d.  Switch off, plug in the Nano alone, switch on: 5 V between 5V and GND at J31. Then add the "
         "other parts one by one.",
        "e.  Connect the E-stop to J3, then measure 12 V at J34 and check which side is + before you "
         "connect the L298N."]),
    ("Mount it, with the printed parts of 10_board_spacers.stl", [
        "L298N: screw M3 \u00d7 16 from the COPPER side with a printed washer under its head, then board, 8 mm spacer, L298N, nut.",
        "     Never leave a washer out: without it the screw head can touch a 12 V track.",
        "     Lower right hole (page 1): turn the spacer's cut-out down and toward W12, and push that wire away from the hole.",
        "Board: 10 mm spacer under each corner, screw M3 \u00d7 25 from below the crane's bottom plate, nut on top."])]


def rect(x, y, w, h, colour, edge="none"):
    """@param x, y, w, h Page mm.  @param colour Fill.  @param edge Outline.  @return SVG rectangle."""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{colour}" stroke="{edge}" stroke-width="0.4"/>'


def solder_side():
    """@return SVG for page 3: the board cut through, once with a normal part and once with a chip on the copper."""
    x, out = 262, [md.text(262, 30, "Solder ONLY on the copper side", 4.4, "start", RED, True, halo=False)]
    for y, chip, title in ((62, False, "Normal parts: they sit on the side WITHOUT copper"),
                           (122, True, "U1 (AD620) and U2 (LM358) only: they sit ON the copper side")):
        out.append(md.text(x, y - 22, title, 3.8, "start", bold=True, halo=False))
        out.append(rect(x, y, 84, 5, "#e6dcb8", "#8a7f55"))
        for leg in (x + 26, x + 58):
            out.append(rect(leg - 7, y + 5, 14, 1.4, "#c98a5e"))
            out.append(rect(leg - 0.6, y - (1 if chip else 9), 1.2, 18 if chip else 18.5, "#777"))
            out.append(f'<path d="M{leg - 4} {y + 6.4}Q{leg - 1} {y + 7} {leg - 0.6} {y + 10.5}H{leg + 0.6}'
                       f'Q{leg + 1} {y + 7} {leg + 4} {y + 6.4}Z" fill="#9fb4c4" stroke="#5b7282" stroke-width="0.3"/>')
        if chip:
            out.append(rect(x + 29, y + 11, 26, 9, "#222"))
            out.append(rect(x + 25.4, y + 15.8, 3.8, 1.2, "#777") + rect(x + 54.8, y + 15.8, 3.8, 1.2, "#777"))
            out.append(md.text(x + 42, y + 15.5, "CHIP", 3.4, colour="#fff", bold=True, halo=False))
        else:
            out.append(rect(x + 25.4, y - 9, 33.2, 1.2, "#777"))
            out.append(rect(x + 31, y - 12, 22, 7, "#e8c48a", "#333"))
            out.append(md.text(x + 42, y - 8.5, "PART", 3.4, bold=True, halo=False))
        out.append(md.text(x + 88, y - 2, "no copper: never solder here", 3.2, "start", halo=False))
        out.append(md.text(x + 88, y + 8, "copper: solder here", 3.2, "start", RED, True, halo=False))
    for i, row in enumerate(("How to solder the two chips:",
                             "\u2022  Do them after the other parts on the board.",
                             "\u2022  Copper facing you, legs in from that side, body about 1 mm above it.",
                             "\u2022  Solder each leg on its copper ring, about 2 seconds, then let it cool.",
                             "\u2022  Neighbouring legs must not beep, except LM358 1-2 and 6-7,",
                             "    which are joined on purpose.",
                             "The Nano's own pins are soldered on the Nano, not on this board.")):
        out.append(md.text(x, 158 + i * 6.8, row, 3.8, "start", bold=not i, halo=False))
    return "".join(out)


def steps_page():
    """@return Page 3: what to do, in order."""
    out, y = [], 30
    for title, rows in STEPS:
        out.append(md.text(12, y, title, 4.4, "start", GREEN, True, halo=False))
        y += 7.6
        for row in rows:
            out.append(md.text(16, y, row, 3.8, "start", halo=False))
            y += 6.8
        y += 3.6
    return md.page(3, "MIRRORED BOARD: how to build and test it", "".join(out) + solder_side(), [])


PARTS = [
    ("Solder on the board", [
        ("1", "Resistor 180 \u03a9, 1 %", "RG1"), ("2", "Resistor 1 k\u03a9", "R2 R10"), ("1", "Resistor 2 k\u03a9", "R11"),
        ("1", "Resistor 2.2 k\u03a9", "R1"), ("3", "Resistor 4.7 k\u03a9", "R5 R12 R13"),
        ("3", "Resistor 10 k\u03a9", "R4 R6 R14"), ("1", "Resistor 16 k\u03a9", "R3"),
        ("2", "Ceramic capacitor 100 nF", "C1 C2"), ("1", "Film capacitor 1 \u00b5F, 5 mm pitch", "C3"),
        ("1", "Electrolytic capacitor 10 \u00b5F, 16 V or more", "C5"), ("1", "Diode 1N5822", "D1"),
        ("1", "Fuse 2 A, 5 \u00d7 20 mm, + 2 PCB clips", "F1"), ("1", "AD620AN, DIP-8 (copper side)", "U1"),
        ("1", "LM358, DIP-8 (copper side)", "U2"), ("5", "Screw terminal 2-pin, 5.08 mm", "J1 J2 J3 J14 J34"),
        ("1", "Screw terminal 4-pin, 5.08 mm", "J7"), ("2", "JST-XH 4-pin + plug with wires", "J17 J19"),
        ("1", "JST-XH 3-pin + plug with wires", "J18"), ("1", "Male pin header strip, 40 pins", "J15 J24 J25 J26 J30 J31"),
        ("2", "Female socket 1 \u00d7 15", "U3"), ("1", "Female socket 1 \u00d7 6", "U7"),
        ("1 m", "Insulated solid wire, 0.6 mm copper", "19 jumpers"),
        ("0.5 m", "Insulated solid wire, 0.8 mm copper", "W4 W8 W12 W20, LM2596")]),
    ("Modules", [
        ("1", "Arduino Nano V3, ATmega328P, pins NOT soldered", "U3"), ("1", "HC-05 module", "U7"),
        ("1", "LM2596 module, set to 7.5 V", "U6"), ("1", "L298N module", "wired")]),
    ("Joined by wires", [
        ("1", "Battery 12 V and its connector", "J1"), ("1", "Power switch", "J2"), ("1", "Emergency stop, NC", "J3"),
        ("1", "Motor with encoder + 100 nF across the motor", "L298N, J19"), ("1", "Load cell", "J7"),
        ("1", "IR module", "J18"), ("1", "HC-SR04", "J17"), ("1", "Top limit switch, NC", "J14"),
        ("1", "LCD 16 \u00d7 2 with I2C module", "J26"), ("1", "HW-061 (PCF8574) module", "J25"),
        ("1", "Buzzer module", "J31"), ("1", "STOP button, NC", "J30"),
        ("3", "Buttons LIFT, LOWER, RESET, NO", "HW-061"), ("1", "MODE key switch", "HW-061"),
        ("3", "LED green, amber, red", "HW-061"), ("3", "Resistor 330 \u03a9", "LEDs")]),
    ("To mount it", [
        ("1", "3D print: 10_board_spacers.stl (15 small pieces)", "corners, L298N"), ("4", "Screw M3 \u00d7 25 + nut", "corners"),
        ("4", "Screw M3 \u00d7 16 + nut", "L298N"), ("1", "Insulating foam tape", "U6")])]


def parts_list():
    """@return Page 4: the parts to buy, in two columns."""
    out = []
    for x, groups in ((12, PARTS[:1]), (216, PARTS[1:])):
        y = 30
        for title, rows in groups:
            out.append(md.text(x, y, title, 4.4, "start", GREEN, True, halo=False))
            y += 7.6
            for row in rows:
                out.append(f'<rect x="{x}" y="{y - 1.7}" width="3.4" height="3.4" fill="none" stroke="#333" '
                           'stroke-width="0.3"/>')
                for dx, s in zip((7, 22, 128), row):
                    out.append(md.text(x + dx, y, s, 3.7, "start", bold=dx == 7, halo=False))
                y += 6.8
            y += 3.6
    return md.page(4, "MIRRORED BOARD: parts list", "".join(out), [
        (None, "All resistors 1/4 W. No IC sockets: U1 and U2 are soldered directly."),
        (None, "Buy a few spare resistors and one spare fuse.")])


def check_parts():
    """Stops when a part on the board is missing from the list.  @return None."""
    listed = " ".join(r[2] for _, rows in PARTS for r in rows).replace(",", "").split()
    missing = {f.GetReference() for f in md.BOARD.GetFootprints() if f.GetReference()[0] != "H"} - set(listed)
    assert not missing, missing


def main():
    """Writes the PDF.  @return None."""
    mo.box = box
    check_parts()
    md.to_pdf([bare_page(mo.jumpers()), copper_page(), steps_page(), parts_list()], 420, 297, PDF)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
