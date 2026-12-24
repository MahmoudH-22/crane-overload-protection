"""Writes ../one_side/mirrored-board.pdf: how to solder, fix and test the one-sided board that was etched mirrored.

Run with KiCad 10's own Python:  "%LOCALAPPDATA%/Programs/KiCad/10.0/bin/python.exe" make_one_side_mirrored.py
The copper of that board is the mirror image of copper-side.pdf. Every page has the USB on the left and the power
connectors on the right: the copper side is drawn as in the team's photo (one_side/board-photo.jpg, straightened to the
board's 120 x 90 mm plus 8 mm around), the side without copper is that view flipped top to bottom.
Positions, pin names and jumpers are measured from the board file.
"""
import base64
import math
import os
import sys

import pcbnew

import make_drawing as md
import make_one_side_pdfs as mo

PDF = md.OUT / "one_side" / "mirrored-board.pdf"
PHOTO, MARGIN = md.OUT / "one_side" / "board-photo.jpg", 8
BOARD = md.BOARD
BLUE, RED, GREEN, ORANGE = "#0b5fa5", "#c1121f", "#0b7a3b", "#d9480f"
NANO = ("TX RX RST GND D2 D3 D4 D5 D6 D7 D8 D9 D10 D11 D12 D13 3V3 REF A0 A1 A2 A3 A4 A5 A6 A7 5V RST GND VIN").split()
CHIPS = {"U1": ("AD620AN", ["RG", "\u2212IN", "+IN", "\u2212VS", "REF", "OUT", "+VS", "RG"]),
         "U2": ("LM358", ["OUT", "\u2212IN", "+IN", "GND", "+IN", "\u2212IN", "OUT", "V+"])}
MODULE = {"+12V": "IN+", "/VIN_7V5": "OUT+"}         # LM2596 holes by net; the GND ones by their neighbour
HC05 = ("STATE", "RXD", "TXD", "GND", "VCC", "EN")


def view(copper):
    """Turns every drawing function to the mirrored board, with the USB on the left on both sides.

    @param copper True: copper side as in the photo, False: bare side.  @return None."""
    md.pg = lambda x, y: (md.X0 + x * md.S, md.Y0 + (y if copper else md.H - y) * md.S)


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
    for old, new in ((">AD620AN<", ">other side<"), (">U2 LM358<", ">U2 other side<"), (">10 \u00b5F 16 V<", "><"),
                     (">U3 ARDUINO NANO<", "><"), (">LM2596 module<", "><")):
        svg = svg.replace(old, new)
    return svg


def chips():
    """@return SVG of U1 and U2 lying on the copper side, with their pin names."""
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
    return "".join(out)


def rect(x, y, w, h, colour, edge="none"):
    """@param x, y, w, h Page mm.  @param colour Fill.  @param edge Outline.  @return SVG rectangle."""
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{colour}" stroke="{edge}" stroke-width="0.4"/>'


def solder_side():
    """@return SVG of the board cut through, once with a normal part and once with a chip on the copper."""
    x, out = 268, [md.text(268, 30, "Solder ONLY on the copper side", 4.4, "start", RED, True, halo=False)]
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
        ("1", "3D print: 10_board_spacers.stl (15 small pieces)", "corners, L298N"),
        ("4", "Screw M3 \u00d7 25 + nut", "corners"),
        ("4", "Screw M3 \u00d7 16 + nut", "L298N"), ("1", "Insulating foam tape", "U6"),
        ("1 m", "Wire 0.75 mm\u00b2, red and black", "12 V parts")])]


def parts_list():
    """@return The parts to buy, in two columns."""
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
    return md.page(0, "PARTS LIST", "".join(out), [
        (None, "All resistors 1/4 W. No IC sockets: U1 and U2 are soldered directly."),
        (None, "Buy a few spare resistors and one spare fuse.")])


def check_parts():
    """Stops when a part on the board is missing from the list.  @return None."""
    listed = " ".join(r[2] for _, rows in PARTS for r in rows).replace(",", "").split()
    missing = {f.GetReference() for f in md.BOARD.GetFootprints() if f.GetReference()[0] != "H"} - set(listed)
    assert not missing, missing

class Only:
    """The board with only some of its parts, so that the drawing functions show just those."""

    def __init__(self, refs):
        """@param refs Part numbers to show."""
        self.refs = refs

    def GetFootprints(self):
        """@return The chosen footprints."""
        return [f for f in BOARD.GetFootprints() if f.GetReference() in self.refs]

    def __getattr__(self, name):
        """@param name Any other board function.  @return The real board's."""
        return getattr(BOARD, name)


def write(x, y, rows, size=3.7, step=6.6):
    """Column of text.  A row that starts with '#' is a heading, with '!' red and bold.

    @param x, y Page mm of the first row.  @param rows Texts.  @param size Text mm.  @param step mm.  @return SVG."""
    out = []
    for s in rows:
        look = {"#": (4.3, GREEN, True), "!": (size, RED, True)}.get(s[:1], (size, "#111", False))
        y += 2.5 if s[:1] == "#" and out else 0
        out.append(md.text(x, y, s.lstrip("#!"), look[0], "start", look[1], look[2], halo=False))
        y += step
    return "".join(out)


def table(x, y, cols, rows, size=3.4, step=6.4):
    """@param x, y Page mm.  @param cols Column offsets.  @param rows Rows, the first is the head.  @return SVG."""
    out = []
    for i, row in enumerate(rows):
        if i % 2:
            out.append(rect(x - 2, y + i * step - step / 2, cols[-1], step, "#f1f4ef"))
        for k, (dx, s) in enumerate(zip(cols, row)):
            out.append(md.text(x + dx, y + i * step, s, size, "start", bold=not i or not k, halo=False))
    return "".join(out)


def place(x, y, scale):
    """@param x, y Page mm of the board's corner.  @param scale Page mm per board mm.  @return None."""
    md.X0, md.Y0, md.S = x, y, scale


def photo():
    """@return SVG of the straightened photo at the board's place."""
    data = base64.b64encode(PHOTO.read_bytes()).decode()
    m = MARGIN * md.S
    return (f'<image x="{md.X0 - m}" y="{md.Y0 - m}" width="{md.W * md.S + 2 * m}" height="{md.H * md.S + 2 * m}" '
            f'preserveAspectRatio="none" href="data:image/jpeg;base64,{data}"/>')


def frame(colour=RED):
    """@param colour Line.  @return SVG of the 120 x 90 cutting line."""
    return (f'<rect x="{md.X0}" y="{md.Y0}" width="{md.W * md.S}" height="{md.H * md.S}" rx="{3 * md.S}" fill="none" '
            f'stroke="{colour}" stroke-width="0.7" stroke-dasharray="4 2"/>')


def mark(x, y, r, s, colour=RED, dx=0, dy=0):
    """Ring round a place on the board with a number tag.

    @param x, y Board mm.  @param r Ring, board mm.  @param s Tag.  @param dx, dy Tag offset, page mm.  @return SVG."""
    px, py = md.pg(x, y)
    tx, ty = px + (dx or r * md.S + 4), py + dy
    return (f'<circle cx="{px:.2f}" cy="{py:.2f}" r="{r * md.S:.2f}" fill="none" stroke="{colour}" stroke-width="0.9"/>'
            f'<circle cx="{tx:.2f}" cy="{ty:.2f}" r="3.4" fill="{colour}"/>'
            + md.text(tx, ty, s, 4, colour="#fff", bold=True, halo=False))


def bare(now=(), before=(), wires=None, old_wires=False):
    """The side without copper.

    @param now Parts of this step.  @param before Parts already on the board, in grey.  @param wires jumpers() or None.
    @param old_wires True: jumpers are already there, in grey.  @return SVG."""
    view(False)
    out = [md.tracks(md.BOTTOM, "#dde4ea", gnd="#dde4ea"), md.holes(md.BOTTOM, "#d9b44a"), md.outline()]
    for i, (_, a, b) in enumerate(wires or (), 1):
        (xa, ya), (xb, yb) = md.pg(*a), md.pg(*b)
        out.append(md.line(xa, ya, xb, yb, "#aaa" if old_wires else RED, 1.1, 'stroke-linecap="round"'))
        if not old_wires:
            out.append(md.text((xa + xb) / 2, (ya + yb) / 2, f"W{i}", 2.6, colour=RED, bold=True))
    try:
        md.BOARD = Only(before)
        out.append(md.parts("#b5b5b5"))
        md.BOARD = Only(now)
        for f in md.BOARD.GetFootprints():
            x0, y0, x1, y1 = box(f)
            out.append(f'<rect x="{x0:.2f}" y="{y0:.2f}" width="{x1 - x0:.2f}" height="{y1 - y0:.2f}" fill="#ffe08a" '
                       'fill-opacity="0.55"/>')
        out += [md.parts("#222"), part_names(), mo.pin_names(skip=("U7",))]
        out += [special_names(f) for f in md.BOARD.GetFootprints()]
    finally:
        md.BOARD = BOARD
    return "".join(out)


SMALL = ["RG1", *(f"R{i}" for i in (1, 2, 3, 4, 5, 6, 10, 11, 12, 13, 14)), "C1", "C2", "C3", "C5", "D1"]
PLUGS = ["U3", "U7", "F1", "J1", "J2", "J3", "J7", "J14", "J15", "J17", "J18", "J19", "J24", "J25", "J26", "J30", "J31", "J34"]


def sides_page():
    """@return Page: which side is which, with the photo and the flipped view."""
    out = []
    place(28, 58, 1.35)
    view(True)
    out += [photo(), frame()]
    for x, y, s in ((13, 14, "U1"), (42, 8, "HC-05"), (22, 51, "ARDUINO NANO"), (7, 27, "LOAD CELL"), (90, 40, "POWER"),
                    (88, 73, "L298N"), (56, 73, "LM2596"), (22, 76, "SENSORS, LCD")):
        px, py = md.pg(x, y)
        out.append(md.text(px, py, s, 4, colour=BLUE, bold=True))
    place(237, 58, 1.35)
    view(False)
    out += [md.tracks(md.BOTTOM, "#cfd8df", gnd="#cfd8df"), md.holes(md.BOTTOM, "#d9b44a"), md.outline()]
    for x, y, s in ((13, 14, "U1"), (42, 8, "HC-05"), (22, 51, "ARDUINO NANO"), (7, 27, "LOAD CELL"), (90, 40, "POWER"),
                    (88, 73, "L298N"), (56, 73, "LM2596"), (22, 76, "SENSORS, LCD")):
        px, py = md.pg(x, y)
        out.append(md.text(px, py, s, 4, colour=BLUE, bold=True))
    out += [md.text(109, 33, "SIDE A: COPPER (your photo)", 6, colour=ORANGE, bold=True, halo=False),
            md.text(318, 33, "SIDE B: NO COPPER (turn the board over)", 6, colour=BLUE, bold=True, halo=False),
            md.text(214, 104, "turn", 4, bold=True, halo=False), md.text(214, 109, "over", 4, bold=True, halo=False),
            md.line(203, 118, 226, 118, GREEN, 1.4, 'marker-end="url(#a)"'),
            write(18, 206, ["#How to turn it", "Turn it like a page of a wall calendar: the top edge goes to the bottom.",
                            "The Nano stays on the LEFT and the power stays on the RIGHT.",
                            "Side A top = side B bottom. That is why the two pictures look upside down to each other.",
                            "The tracks in light grey on side B are on the other side: you can't see them on the real board."]),
            write(237, 206, ["#What goes where", "Side B (no copper): ALL parts and wire jumpers sit here, legs go through the holes.",
                             "Side A (copper): only the 2 chips U1 (AD620) and U2 (LM358) sit here.",
                             "!Soldering: always on side A, the copper. Never on side B.",
                             "In this file every page says at the top which side you are looking at."])]
    return "WHICH SIDE IS WHICH", "".join(out)


def prepare_page():
    """@return Page: cutting, drilling and checking before soldering."""
    place(38, 44, 2)
    view(True)
    out = [photo(), frame()]
    for x, y in ((70.3, 49), (107.3, 49), (70.3, 86), (107.3, 86)):
        out.append(mark(x, y, 2.6, "1", dx=-9.5))
    for x, y in ((5, 5), (115, 5), (5, 85), (115, 85)):
        out.append(mark(x, y, 4, "2", BLUE, dx=0.01))
    out += [mark(104, 48.5, 4.6, "4", ORANGE, dx=0.01, dy=-13), mark(5, 73.5, 5, "5", ORANGE, dx=14),
            md.text(158, 22, "SIDE A: COPPER", 5, colour=ORANGE, bold=True, halo=False)]
    out.append(write(302, 32, [
        "#1  Drill the 4 L298N holes", "They only have two tiny holes each now.", "Make them 3.2 mm, exactly in the middle of",
        "the thin circle: 12 V copper is close to two.", "Start with 1.5 mm.",
        "#2  Check the 4 corner holes", "An M3 screw must pass. If not: 3.2 mm.",
        "#3  Cut the board", "Cut on the red dashed line: 120 \u00d7 90 mm.",
        "The faint lines on your board show it.", "Do it BEFORE soldering, then sand the edge.",
        "#4  Weak thin track", "It joins J3 RET to R4 (E-stop signal).", "Beep it from end to end. If it is broken,",
        "solder a thin wire along it.",
        "#5  Dark corner of the photo", "I can't see it well. No beep between", "the outer track (GND) and the inner",
        "round pad (5V).", "#6  Clean and test holes", "Clean the copper with fine steel wool.",
        "Try every part before soldering.", "If it does not go in, use the drill below."], 3.6, 6.2))
    out.append(table(24, 252, (0, 24, 230), [("Drill", "For these parts"),
                     ("1.0 mm", "pin headers, white plugs, Nano and HC-05 sockets, 0.8 mm jumper wire"),
                     ("1.3 mm", "screw terminals J1 J2 J3 J7 J14 J34 and the fuse clips"),
                     ("1.6 mm", "diode D1 (thick legs)")], 3.6, 6.6))
    out.append(write(270, 258, ["Photo check: I compared all tracks with the design.", "No missing track and no touching tracks seen.",
                                "A photo can't prove it: always beep as well."], 3.6))
    return "BEFORE SOLDERING: drill, cut, check", "".join(out)


def step(refs, before, wires, old, extra):
    """@param refs, before, wires, old As in bare().  @param extra SVG list.  @return SVG of a soldering page."""
    place(42, 38, 2)
    return bare(refs, before, wires, old) + md.text(162, 29, "SIDE B: NO COPPER (parts sit here, solder on the other side)", 5,
                                                    colour=BLUE, bold=True, halo=False) + "".join(extra)


def jumper_page(wires):
    """@param wires jumpers().  @return Page: the wire jumpers with their lengths."""
    thick = {"BAT_IN", "+12V", "+12V_MOT"}
    rows = [("Wire", "Cut", "Copper")]
    for i, (net, a, b) in enumerate(wires, 1):
        big = net in thick or net == "GND" and a[0] > 95
        rows.append((f"W{i}", f"{math.ceil(math.dist(a, b)) + 12} mm", "0.8 mm" if big else "0.6 mm"))
    assert [r[0] for r in rows if r[2] == "0.8 mm"] == ["W4", "W8", "W12", "W20"]
    return "STEP 1: the 23 wire jumpers", step((), (), wires, False, [
        table(330, 32, (0, 22, 46, 76), rows, 3.5, 6.6),
        write(24, 232, ["Use insulated wire. The cut length already includes 6 mm for each end: strip about 5 mm there.",
                        "Push both ends through from side B, bend them a little, turn the board over and solder on the copper.",
                        "Keep each wire flat on the board. The Nano, the LM2596 and the L298N go over some of them.",
                        "Cut the ends short after soldering (about 1.5 mm).",
                        "!Beep every jumper from end to end before you go on."])])


def small_page(wires):
    """@param wires jumpers().  @return Page: resistors, capacitors and the diode."""
    rows = [("Value", "Parts", "Colour rings (5 % type)"), ("180 \u03a9", "RG1", "brown grey brown"),
            ("1 k\u03a9", "R2 R10", "brown black red"), ("2 k\u03a9", "R11", "red black red"), ("2.2 k\u03a9", "R1", "red red red"),
            ("4.7 k\u03a9", "R5 R12 R13", "yellow violet red"), ("10 k\u03a9", "R4 R6 R14", "brown black orange"),
            ("16 k\u03a9", "R3", "brown blue orange"), ("100 nF", "C1 C2", "marked 104"), ("1 \u00b5F film", "C3", "marked 105"),
            ("10 \u00b5F", "C5", "+ is the long leg"), ("1N5822", "D1", "grey ring = band")]
    return "STEP 2: resistors, capacitors, diode", step(SMALL, (), wires, True, [
        table(324, 36, (0, 20, 45, 92), rows, 3.3, 7),
        write(324, 128, ["#Which way round?", "Resistors, C1, C2, C3: any way.", "!C5: long leg (+) at the blue +.",
                         "!D1: ring at the pin marked \u201cband\u201d.", "",
                         "Your 1 % resistors may have 5 rings:", "measure them with the multimeter."], 3.6),
        write(24, 232, ["Yellow = solder now. Grey = already on the board.",
                        "Bend the legs, push the part flat on side B, bend the legs a little outward, solder on side A, cut the legs.",
                        "D1 gets warm: leave it about 2 mm above the board."])])


def plug_page(wires):
    """@param wires jumpers().  @return Page: sockets, headers, connectors, fuse."""
    return "STEP 3: sockets, pin headers, connectors, fuse clips", step(PLUGS, SMALL, wires, True, [
        write(330, 36, ["#Solder in this order", "1. Nano sockets: 2 strips of 15", "2. HC-05 socket: 1 strip of 6",
                        "3. Pin headers J15 J24 J25", "    J26 J30 J31", "4. White plugs J17 J18 J19", "5. Screw terminals",
                        "6. Fuse clips F1", "#Wire openings", "J1 J3 J34: to the right edge", "J7: to the left edge",
                        "J2 J14: to the side of the", "    small black arrow"], 3.6),
        write(24, 232, ["Yellow = solder now. Grey = already on the board.",
                        "Straight sockets: plug the two strips on the Nano's pins, or on a pin header, while you solder one pin at each end.",
                        "Fuse clips: the small stops go to the outside. Put the fuse in while soldering, so the clips stay in line.",
                        "!Now write with a marker on side B: + and \u2212 at J1, 12V and GND at J34, as in the picture.",
                        "The blue pin names here are correct for YOUR board. The older pictures and tables are not."])])


def chip_page():
    """@return Page: the two chips on the copper side."""
    place(24, 38, 1.9)
    view(True)
    out = [md.tracks(md.BOTTOM, "#e6bfa4", gnd="#e6bfa4"), md.holes(md.BOTTOM, "#c98a5e"), md.outline(), chips(),
           md.text(138, 29, "SIDE A: COPPER (as in your photo)", 5, colour=ORANGE, bold=True, halo=False)]
    side = solder_side()
    out.append(side)
    out.append(write(24, 222, ["#U1 = AD620, U2 = LM358", "Both chips lie on the copper side. Pin 1 is red; the white half-moon shows the notch of the chip.",
                               "Put the legs in from side A and solder them on side A, about 2 seconds a leg.",
                               "!Check the notch twice. A chip the wrong way round can burn.",
                               "No sockets: a socket would cover its own solder points on this side.",
                               "After this step beep pin 4 to pin 7 of U1, and pin 4 to pin 8 of U2: no beep allowed."]))
    return "STEP 4: the two chips U1 and U2", "".join(out)


def module_page(wires):
    """@param wires jumpers().  @return Page: LM2596, Nano and HC-05."""
    place(24, 38, 1.6)
    body = bare(("U3", "U7", "U6"), SMALL, wires, True)
    out = [body, md.text(120, 29, "SIDE B: NO COPPER", 5, colour=BLUE, bold=True, halo=False)]
    x, y, w, h = 268, 46, 46, 92                                     # LM2596 seen from above, 2:1
    out += [md.text(x + w / 2, 29, "LM2596 on side B", 4.6, colour=GREEN, bold=True, halo=False),
            rect(x, y, w, h, "#dbe9f7", "#333"), rect(x + 12, y + 34, 22, 22, "#c9c9c9", "#555"),
            md.text(x + w / 2, y + 45, "MODULE", 3.4, bold=True, halo=False)]
    corners = (("OUT+", 5, 5, "OUT+", w - 5, -9, RED), ("OUT\u2212", w - 5, 5, "OUT\u2212", 5, -9, "#222"),
               ("IN+", 5, h - 5, "IN+", w - 5, h + 9, RED), ("IN\u2212", w - 5, h - 5, "IN\u2212", 5, h + 9, "#222"))
    for name, cx, cy, hole, hx, hy, colour in corners:
        out += [md.line(x + cx, y + cy, x + hx, y + hy, colour, 1.2),
                f'<circle cx="{x + cx}" cy="{y + cy}" r="1.8" fill="#d9b44a" stroke="#333" stroke-width="0.3"/>',
                f'<circle cx="{x + hx}" cy="{y + hy}" r="2" fill="#d9b44a" stroke="#333" stroke-width="0.3"/>',
                md.text(x + cx + (4 if cx < 9 else -4), y + cy + (5 if cy < 9 else -5), name, 2.9,
                        "start" if cx < 9 else "end", bold=True, halo=False),
                md.text(x + hx + (4 if hx > 9 else -4), y + hy, "hole " + hole, 3, "start" if hx > 9 else "end", BLUE, True)]
    out.append(write(338, 44, ["#LM2596", "1. Solder 4 wires of 40 mm", "    in the holes.", "2. Lead them out at the",
                               "    two short ends.", "3. Foam tape under the", "    module, then press it on.",
                               "4. Solder the wires to its", "    corners, name to name.", "!The wires cross. That is right.",
                               "!Leave OUT+ open until", "!the 7.5 V test (page 10)."], 3.6))
    a, b = 24, 214                                                    # Nano from the side
    out += [md.text(a, b - 8, "Nano from the side: UPSIDE DOWN, chip and USB look at the board", 4.3, "start", GREEN, True, halo=False),
            rect(a, b + 32, 110, 4, "#e6dcb8", "#8a7f55"), rect(a, b + 36, 110, 1, "#c98a5e"),
            rect(a + 18, b + 15, 76, 17, "#444"), rect(a + 18, b + 4, 88, 3, "#2a6fb0"), rect(a + 18, b + 7, 76, 5, "#222"),
            rect(a - 2, b + 7, 16, 7, "#bbb", "#555"), rect(a + 14, b + 4, 5, 3, "#2a6fb0"),
            md.text(a + 6, b + 10.5, "USB", 3, bold=True, halo=False),
            md.text(a + 56, b + 23.5, "SOCKET", 3.2, colour="#fff", bold=True, halo=False),
            md.text(a + 113, b + 5.5, "Nano: its empty side is up", 3.4, "start", halo=False),
            md.text(a + 113, b + 34, "board, copper below", 3.4, "start", halo=False)]
    out += [rect(a + 22 + 5 * i, b + 12, 0.9, 6, "#d9b44a") for i in range(15)]
    out.append(write(24, 262, ["Solder the Nano's pins so they stick out on the side of the chip and USB. Leave the 2 \u00d7 3 pin strip off.",
                               "!Before power: VIN of the Nano must be in the hole VIN, TX in the hole TX. USB at the left edge."]))
    out.append(write(262, 188, ["#Arduino Nano", "Buy it with loose pins. Pins already soldered the normal", "way do not fit: every signal would be wrong.",
                                "#HC-05", "Turn it so its VCC pin is in the hole marked VCC.", "Then read all 6 names on it against the board:",
                                "EN, VCC, GND, TXD, RXD, STATE.", "!One pin moved to the side can burn it.",
                                "#Order", "Plug in the Nano and the HC-05 only when page 10", "tells you to."], 3.7))
    return "STEP 5: LM2596, Arduino Nano, HC-05", "".join(out)


def stack(x, base, layers, middle):
    """Screw joint seen from the side.

    @param x Left.  @param base Bottom, page mm.  @param layers (height, half width, colour, label), bottom up.
    @param middle Screw x.  @return SVG."""
    out, y = [], base
    for height, half, colour, label in layers:
        y -= height
        out.append(rect(middle - half, y, 2 * half, height, colour, "#444"))
        if not label:
            continue
        out.append(md.text(x + 100, y + height / 2, label, 3.6, "start", halo=False))
        out.append(md.line(middle + half + 1, y + height / 2, x + 98, y + height / 2, "#999", 0.25))
    out.append(rect(middle - 1.5 * 4 / 2, y - 6, 6, base - y + 4, "#8d99a6"))
    return "".join(out)


def fixing_page():
    """@return Page: fixing the L298N and the board with the printed parts."""
    out = [md.text(24, 30, "A.  L298N on side B, 4 screws M3 \u00d7 16", 4.8, "start", GREEN, True, halo=False),
           stack(24, 122, [(7, 11, "#8d99a6", "screw head M3 \u00d7 16, on the copper side"),
                           (4.8, 18, "#5aa0d8", "printed WASHER 1.2 mm, never leave it out"),
                           (1.5, 45, "#c98a5e", ""), (6.4, 45, "#e6dcb8", "controller board, copper side down"),
                           (32, 14, "#5aa0d8", "printed L298N SPACER 8 mm"), (6.4, 45, "#c0392b", "L298N board, heat sink up"),
                           (9.6, 11, "#8d99a6", "nut M3")], 70),
           md.text(222, 30, "B.  Board on the crane's bottom plate, 4 screws M3 \u00d7 25", 4.8, "start", GREEN, True, halo=False),
           stack(222, 150, [(7, 11, "#8d99a6", "screw head M3 \u00d7 25, from below"), (28, 45, "#c9a26b", "bottom plate, 7 mm MDF"),
                            (40, 16, "#5aa0d8", "printed BOARD SPACER 10 mm"), (1.5, 45, "#c98a5e", ""),
                            (6.4, 45, "#e6dcb8", "controller board, copper side down"), (9.6, 11, "#8d99a6", "nut M3")], 268)]
    out.append(write(24, 142, ["The 4 holes are the ones you drilled to 3.2 mm.", "Heat sink to the top edge of side B, the 12V / GND / 5V terminal to the middle.",
                               "In the hole next to W12: turn the spacer's cut-out down and toward W12,", "and push that wire away from the hole.",
                               "!Without the washers a screw head can touch a 12 V track.",
                               "Nothing metal on the bottom of the L298N may touch the jumpers."], 3.6))
    out.append(write(222, 166, ["The chips U1 and U2 hang below the board: the 10 mm spacers give them room.",
                                "Side B is up, USB to the back of the crane, power side to the mast.",
                                "Tighten by hand only, the printed spacers can crack."], 3.6))
    rows = [("L298N", "Joins", "Wire"), ("12V", "J34 pin 12V", "thick, 0.75 mm\u00b2"), ("GND", "J34 pin GND", "thick, 0.75 mm\u00b2"),
            ("5V", "nothing: leave it empty", ""), ("ENA", "J15 pin ENA", "take the ENA jumper cap off, use the pin next to IN1"),
            ("IN1", "J15 pin IN1", ""), ("IN2", "J15 pin IN2", ""), ("OUT1", "motor M1 (often red)", "100 nF across M1 and M2, at the motor"),
            ("OUT2", "motor M2 (often white)", ""), ("5V-EN cap", "leave it ON", "")]
    out += [md.text(24, 197, "C.  L298N wires", 4.8, "start", GREEN, True, halo=False), table(24, 206, (0, 28, 82, 176), rows, 3.5, 6.6),
            write(222, 197, ["#D.  Order", "1. Finish tests a to e on page 10 first.", "2. Fix the L298N on the board (A), then its wires (C).",
                             "3. Lower the board through the panel opening (B).", "4. Battery beside the board, strapped down, plugged in last.",
                             "", "The L298N gets hot at full load: keep wires off the heat sink."], 3.7)]
    return "STEP 6: fixing with the printed parts", "".join(out)


def cable_page():
    """@return Page: what goes in every connector."""
    rows = [("Connector", "Pin on the board \u2192 wire", "Note"),
            ("J1  12V IN", "+ \u2192 battery +,  \u2212 \u2192 battery \u2212", "read + and \u2212 on side B; plug in last"),
            ("J2  POWER SWITCH", "A and B \u2192 the two switch contacts", "any way round"),
            ("J3  E-STOP", "OUT and RET \u2192 the NC contacts", "any way round; closed = motor has power"),
            ("J34  MOTOR 12V", "12V \u2192 L298N 12V,  GND \u2192 L298N GND", "measure before connecting (test e)"),
            ("J15  TO L298N", "ENA, IN1, IN2 \u2192 the same names", ""),
            ("J14  TOP LIMIT", "COM and NC \u2192 the same names on the switch", "without it the motor can't lift"),
            ("J7  LOAD CELL", "E+ red, E\u2212 black, S+ green, S\u2212 white", "usual colours; check your cell's label"),
            ("J17  ULTRASONIC", "5V \u2192 VCC, TRIG, ECHO, GND", "HC-SR04"),
            ("J18  IR TOP", "5V \u2192 VCC, GND, OUT", ""),
            ("J19  ENCODER", "5V \u2192 VCC (blue), GND (black), A \u2192 C1 (yellow), B \u2192 C2 (green)", "read the names on the encoder"),
            ("J26  LCD", "5V \u2192 VCC, GND, SDA, SCL", ""),
            ("J25  PANEL", "5V \u2192 VCC, GND, SDA, SCL", "HW-061 board in the lid"),
            ("J30  STOP", "D12 and GND \u2192 the NC contacts", "any way round"),
            ("J31  BUZZER", "D6 \u2192 signal, 5V \u2192 VCC, GND", "buzzer module"),
            ("J24  SPARE", "nothing", "")]
    return "STEP 7: which wire goes where", (table(24, 36, (0, 52, 190, 330), rows, 4, 10) + write(24, 210, [
        "!Always follow the pin name, never the position or the colour alone.",
        "On this mirrored board the pins are in the opposite order to the older drawings.",
        "White JST plugs: put the crimped wires in the housing in the order of the blue names on the step 3 page. Bought cables may have",
        "another order: check each wire with the beep before you plug it in.",
        "A swapped 5V and GND can burn a sensor, so measure 5 V at the empty plug first."], 4, 7.4))


def test_page():
    """@return Page: the tests in order."""
    return "TESTS: in this order", write(24, 34, [
        "#Without power (Nano, HC-05, sensors and L298N not connected, fuse in)", "\u2022  J1 + to J1 \u2212 : no steady beep.",
        "\u2022  5V to GND at the Nano socket: no steady beep.", "\u2022  VIN to GND at the Nano socket: no steady beep.",
        "\u2022  Beep each jumper again, and every solder point that looks dull or has a crack.",
        "#a.  First power, OUT+ wire of the LM2596 still open", "Connect the switch to J2 and the battery to J1, + to +. Switch on.",
        "Smoke, smell or something hot: switch off at once and look for the fault.",
        "#b.  Set the LM2596", "Measure at its OUT+ and OUT\u2212 corners. Turn the small screw until it shows 7.5 V. Switch off.",
        "#c.  Solder the OUT+ wire", "Switch on: 7.5 V between VIN and GND at the Nano socket. Switch off.",
        "#d.  Nano", "Upload Blink to the new Nano with USB first, before it goes on the board. Then plug it in upside down, USB cable out.",
        "Switch on: 5 V between 5V and GND at J31. Switch off. Then add the HC-05, then the sensors one by one, power off each time.",
        "#e.  E-stop and motor power", "Connect the E-stop to J3 and switch on. At J34: 12 V between 12V and GND (about 0.3 V less than the battery).",
        "Press the E-stop: it must fall to 0 V. Switch off, fix and wire the L298N.",
        "#f.  Motor, with no load on the hook", "Hold LIFT for a moment. If it lowers, swap OUT1 and OUT2.",
        "!USB and battery: switch the battery off and press the E-stop when you upload code."], 4, 7.1)


def main():
    """Writes the PDF.  @return None."""
    mo.box = box
    check_parts()
    wires = mo.jumpers()
    pages = [sides_page(), prepare_page(), jumper_page(wires), small_page(wires), plug_page(wires), chip_page(),
             module_page(wires), fixing_page(), cable_page(), test_page()]
    svgs = [md.page(0, title, body, []) for title, body in pages] + [parts_list()]
    svgs = [s.replace("page 0 of 4", f"page {i} of {len(svgs)}") for i, s in enumerate(svgs, 1)]
    md.to_pdf(svgs, 420, 297, PDF)
    sys.stdout.flush()
    os._exit(0)


if __name__ == "__main__":
    main()
