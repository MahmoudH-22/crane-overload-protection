"""Draws the crane controller board (Arduino Nano carrier, 4 zones) and how it fits the base, to scale, as SVG + PNG.

Layout only: part outlines at real size, connectors with their pin names, modules where they plug in. No traces:
the connections are the full-crane wiring (`full-crane-wiring.png`, docs/exp/01, pin map in docs/exp/09).
The board is sized for the electronics bay of the base (`mechanical/design/crane-structure-3d.html`): it goes in
through the 180 x 100 control-panel opening and sits on the 4 standoff holes already in the bottom plate.

Run from this folder:  python make_pcb_layout.py   -> ../pcb-layout-nano.svg / .png (120 x 90, no text),
    ../pcb-layout-nano-labelled.svg / .png (earlier 168 x 90 with all labels), ../pcb-fit-base-box.svg / .png
"""
from pathlib import Path

from make_diagrams import render_png

OUT = Path(__file__).resolve().parent.parent
W, H = 120.0, 90.0           # board size in mm: the smallest that still spans the 110 x 80 hole pattern
S = 9.0                      # px per mm in the SVG
OX, OY = 40.0, 100.0         # board origin in the SVG (px)
CANVAS_W, CANVAS_H = int(OX + W * S + 600), int(OY + H * S + 120)  # whole numbers: the browser's --window-size
BX0, BZ0 = -255.0, 35.0      # board corner (u = 0, v = 0) in base coordinates: x toward the mast, z toward the front
HOLES = [(5.0, 5.0), (115.0, 5.0), (5.0, 85.0), (115.0, 85.0)]  # = bottom-plate holes x -250 / -140, z 40 / 120
LW, LH = 168.0, 90.0         # the earlier labelled board (pcb-layout-nano-labelled), same holes 6 mm further in
LHOLES = [(11.0, 5.0), (121.0, 5.0), (11.0, 85.0), (121.0, 85.0)]

BAT_X0, BAT_X1, BAT_Z0, BAT_Z1 = -112.0, -37.0, 15.0, 125.0  # battery space beside the board, base coordinates
BAT_H = 40.0                 # its height on the bottom plate: stays under the E-stop

SILK = "#f4f4f0"
BOARD = "#1d7a3c"
GOLD = "#d4a64a"
FONT = "Consolas, 'DejaVu Sans Mono', monospace"
parts = []
show_silk = False            # True only while drawing the labelled board


def add(svg):
    """Appends raw SVG (in board mm units).

    @param svg SVG text.  @return None.
    """
    parts.append(svg)


def text(x, y, s, size=2.2, anchor="middle", bold=False, color=SILK, rotate=0):
    """Text in mm. Silkscreen text (colour SILK) is left out unless show_silk is set (labelled board only).

    @param x, y Position (baseline).  @param s Text.  @param size Height in mm.  @param anchor start / middle / end.
    @param bold Bold text.  @param color Fill.  @param rotate Degrees around (x, y).  @return None.
    """
    if color == SILK and not show_silk:
        return
    s = s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    rot = f' transform="rotate({rotate} {x} {y})"' if rotate else ""
    weight = ' font-weight="bold"' if bold else ""
    add(f'<text x="{x}" y="{y}" font-size="{size}" text-anchor="{anchor}" fill="{color}" '
        f'font-family="{FONT}"{weight}{rot}>{s}</text>')


def rect(x, y, w, h, fill, stroke="none", sw=0.25, r=0.0, extra=""):
    """Rectangle in mm.

    @param x, y Top-left.  @param w, h Size.  @param fill Fill.  @param stroke Stroke.  @param sw Stroke width.
    @param r Corner radius.  @param extra Extra attributes.  @return None.
    """
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" stroke="{stroke}" '
        f'stroke-width="{sw}" {extra}/>')


def circle(x, y, r, fill, stroke="none", sw=0.2):
    """Circle in mm.

    @param x, y Centre.  @param r Radius.  @param fill Fill.  @param stroke Stroke.  @param sw Stroke width.
    @return None.
    """
    add(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')


def pad(x, y, square=False):
    """A through-hole pad (1.7 mm, gold) with its drill.

    @param x, y Centre.  @param square Square pad (pin 1).  @return None.
    """
    if square:
        rect(x - 0.85, y - 0.85, 1.7, 1.7, GOLD)
    else:
        circle(x, y, 0.85, GOLD)
    circle(x, y, 0.4, "#5b4a2a")


def screw(x, y, n, vertical, names, title="", title_side="top", entry_right=False):
    """Screw terminal block, 5.08 mm pitch, 8 mm deep.

    @param x, y Top-left of the body.  @param n Positions.  @param vertical Positions stacked along y.
    @param names Pin names (printed beside each position).  @param title Connector name.
    @param title_side Where the title goes: top / bottom / right.
    @param entry_right Vertical block with the wire entry on its right side (board's right edge).  @return None.
    """
    p = 5.08
    w, h = (8.0, n * p) if vertical else (n * p, 8.0)
    rect(x, y, w, h, "#3aa85a", "#1f6b37", 0.3, 0.6)
    for i in range(n):
        cx, cy = (x + (3.4 if entry_right else 4.6), y + p / 2 + i * p) if vertical else (x + p / 2 + i * p, y + 4.6)
        circle(cx, cy, 1.55, "#c9ced1", "#7a8186", 0.25)
        add(f'<line x1="{cx - 1.1}" y1="{cy + 1.1}" x2="{cx + 1.1}" y2="{cy - 1.1}" stroke="#555" '
            f'stroke-width="0.45"/>')
        if vertical:
            rect(x + (6.0 if entry_right else 0.4), cy - 1.3, 1.6, 2.6, "#1f6b37")  # wire entry
            text(x + w + 1.0, cy + 0.8, names[i], 1.9, "start")
        else:
            rect(cx - 1.3, y + 0.4, 2.6, 1.6, "#1f6b37")
            text(cx, y + h + 2.6, names[i], 1.9)
    if title:
        if title_side == "top":
            text(x + w / 2, y - 1.2, title, 2.2, bold=True)
        elif title_side == "bottom":
            text(x + w / 2, y + h + 5.3, title, 2.2, bold=True)
        else:
            text(x + w + 1.0, y - 1.2, title, 2.2, "start", bold=True)


def header(x, y, n, names, title="", female=False, below=True, pitch=2.54, color="#1b1b1b"):
    """Horizontal pin header (or JST-XH when pitch 2.5 and a light colour), pins along x from (x, y) = first pin.

    @param x, y First pin centre.  @param n Pins.  @param names Pin names (under or over each pin).  @param title Name.
    @param female Socket (dark holes) instead of pins.  @param below Names under the header.  @param pitch Pin pitch.
    @param color Body colour.  @return None.
    """
    body_h = 5.75 if pitch == 2.5 else 2.54
    rect(x - pitch / 2, y - body_h / 2, n * pitch, body_h, color, "#000", 0.15, 0.3)
    for i in range(n):
        cx = x + i * pitch
        if female:
            rect(cx - 0.45, y - 0.45, 0.9, 0.9, "#000")
        else:
            rect(cx - 0.32, y - 0.32, 0.64, 0.64, GOLD)
        if names and max(len(nm) for nm in names) <= 2:
            text(cx, y + body_h / 2 + 2.3 if below else y - body_h / 2 - 1.0, names[i], 1.5)
        elif names:  # longer names: vertical, reading upwards, under the pin
            text(cx + 0.55, y + body_h / 2 + 0.8, names[i], 1.5, "end", rotate=-90)
    if title:
        text(x + (n - 1) * pitch / 2, y - body_h / 2 - (1.2 if below else 3.6), title, 2.2, bold=True)


def resistor(x, y, vertical, ref, value, label_side="right"):
    """Axial resistor (10.16 mm pad span) with ref and value.

    @param x, y First pad.  @param vertical Along y.  @param ref, value Labels.  @param label_side right / left /
    top / bottom / none.  @return None.
    """
    span = 10.16
    x2, y2 = (x, y + span) if vertical else (x + span, y)
    add(f'<line x1="{x}" y1="{y}" x2="{x2}" y2="{y2}" stroke="#b9b9b9" stroke-width="0.45"/>')
    mx, my = (x + x2) / 2, (y + y2) / 2
    bw, bh = (2.4, 6.0) if vertical else (6.0, 2.4)
    rect(mx - bw / 2, my - bh / 2, bw, bh, "#e8cfa0", "#a88a5a", 0.15, 1.0)
    for k, col in enumerate(("#7b3f00", "#111", "#c0392b", "#d4af37")):
        off = -1.8 + k * 1.1
        if vertical:
            rect(mx - 1.2, my + off, 2.4, 0.5, col)
        else:
            rect(mx + off, my - 1.2, 0.5, 2.4, col)
    pad(x, y)
    pad(x2, y2)
    lbl = f"{ref} {value}"
    if label_side == "right":
        text(mx + 2.2, my + 0.7, lbl, 1.7, "start")
    elif label_side == "left":
        text(mx - 2.2, my + 0.7, lbl, 1.7, "end")
    elif label_side == "top":
        text(mx, my - 2.2, lbl, 1.7)
    elif label_side == "bottom":
        text(mx, my + 3.6, lbl, 1.7)


def ceramic(x, y, ref, value, label_side="right"):
    """Ceramic disc capacitor (2.54 mm pads, horizontal).

    @param x, y Centre.  @param ref, value Labels.  @param label_side right / left / bottom / none.  @return None.
    """
    add(f'<ellipse cx="{x}" cy="{y}" rx="2.3" ry="1.5" fill="#e0a526" stroke="#9c6f10" stroke-width="0.2"/>')
    pad(x - 1.27, y + 2.6)
    pad(x + 1.27, y + 2.6)
    lbl = f"{ref} {value}"
    if label_side == "right":
        text(x + 3.0, y + 0.7, lbl, 1.7, "start")
    elif label_side == "left":
        text(x - 3.0, y + 0.7, lbl, 1.7, "end")
    elif label_side == "bottom":
        text(x, y + 6.3, lbl, 1.7)


def dip8(cx, cy, name, ref):
    """DIP-8 in a socket, pins along x (pin 1 bottom-left), notch on the left.

    @param cx, cy Centre.  @param name Chip marking.  @param ref Reference.  @return None.
    """
    rect(cx - 5.6, cy - 5.0, 11.2, 10.0, "#2a2a2a", "#111", 0.2, 0.4)   # socket
    for i in range(4):
        px = cx - 3.81 + i * 2.54
        pad(px, cy + 3.81, square=(i == 0))
        pad(px, cy - 3.81)
    rect(cx - 4.9, cy - 3.1, 9.8, 6.2, "#151515", "#000", 0.15, 0.3)
    add(f'<path d="M {cx - 4.9} {cy - 0.9} A 0.9 0.9 0 0 1 {cx - 4.9} {cy + 0.9}" fill="#444"/>')
    circle(cx - 3.8, cy + 2.0, 0.35, "#444")
    text(cx + 0.4, cy + 0.6, name, 1.6, color="#bdbdbd")
    text(cx, cy - 6.0, ref, 1.9, bold=True)


def film(x, y, ref, value):
    """Film box capacitor (5 mm pitch), vertical.

    @param x, y Top-left.  @param ref, value Labels.  @return None.
    """
    rect(x, y, 4.6, 7.4, "#c0392b", "#7d2219", 0.2, 0.5)
    text(x + 2.3, y + 4.4, "1µ", 1.5, color="#fff")
    text(x + 2.3, y + 10.0, f"{ref} {value}", 1.5)


def electrolytic(x, y, ref, value):
    """Radial electrolytic, top view.

    @param x, y Centre.  @param ref, value Labels.  @return None.
    """
    circle(x, y, 2.6, "#1d3557", "#0c1b2e", 0.25)
    add(f'<path d="M {x + 1.6} {y - 2.05} A 2.6 2.6 0 0 1 {x + 1.6} {y + 2.05}" fill="none" stroke="#c9d6e3" '
        f'stroke-width="0.8"/>')
    add(f'<path d="M {x - 1.2} {y} h 2.4 M {x} {y - 1.2} v 2.4" stroke="#8aa1b8" stroke-width="0.3"/>')
    text(x, y + 5.0, f"{ref} {value}", 1.7)


def standoff(x, y):
    """M3 standoff / mounting hole under a module.

    @param x, y Centre.  @return None.
    """
    circle(x, y, 2.6, GOLD)
    circle(x, y, 1.6, "#bfc4c8", "#8a9096", 0.2)


def mounting_hole(x, y):
    """Board mounting hole (M3) with a plated ring.

    @param x, y Centre.  @return None.
    """
    circle(x, y, 3.1, GOLD)
    circle(x, y, 1.65, "#f7f7f5")


def nano_h(x, y):
    """Arduino Nano lying along x with the USB end on the left (toward the back panel), on two 15-pin sockets.

    @param x, y Top-left of the Nano's board (43.2 x 18.5 mm).  @return None.
    """
    w, h = 43.2, 18.5
    top = ["D12", "D11", "D10", "D9", "D8", "D7", "D6", "D5", "D4", "D3", "D2", "GND", "RST", "RX0", "TX1"]
    bottom = ["D13", "3V3", "REF", "A0", "A1", "A2", "A3", "A4", "A5", "A6", "A7", "5V", "RST", "GND", "VIN"]
    ry1, ry2 = y + 1.63, y + h - 1.63
    x0 = x + w / 2 - 7 * 2.54 + 2.0
    for row in (ry1, ry2):
        rect(x0 - 1.8, row - 1.5, 14 * 2.54 + 3.6, 3.0, "#111", "#000", 0.15)   # sockets (peek out)
    rect(x, y, w, h, "#0d5aa7", "#08427c", 0.3, 0.8)
    for i in range(15):
        px = x0 + i * 2.54
        for row, names, dy in ((ry1, top, 2.3), (ry2, bottom, -1.5)):
            circle(px, row, 0.75, GOLD)
            circle(px, row, 0.32, "#3b2f17")
            text(px, row + dy, names[i], 0.95, color="#e8f1ff")
    cx, cy = x + 22.0, y + h / 2
    add(f'<rect x="{cx - 3.0}" y="{cy - 3.0}" width="6.0" height="6.0" fill="#1a1a1a" '
        f'transform="rotate(45 {cx} {cy})"/>')
    text(cx, cy + 0.5, "328P", 1.2, color="#888")
    rect(x + 13.0, cy - 1.8, 2.4, 3.6, "#d8d8d8", "#999", 0.15, 0.3)          # reset button
    circle(x + 14.2, cy, 0.8, "#c0392b")
    rect(x - 1.8, cy - 3.9, 8.3, 7.8, "#c9ced3", "#7f868c", 0.3, 0.4)          # mini-USB, sticks out at the left
    rect(x - 1.8, cy - 2.6, 1.6, 5.2, "#6e757b")
    text(x + 35.5, cy + 0.8, "NANO", 2.0, bold=True, color="#e8f1ff")


def lm2596(x, y):
    """LM2596 buck module (21.08 x 43.18 mm), standing along v, input at the top, output at the bottom.

    Pads and parts from docs/datasheets/LM2596S-DC-DC.pdf (Handsontec), turned 90 degrees clockwise, which puts the
    + pads on the right.
    @param x, y Top-left.  @return None.
    """
    rect(x, y, 21.08, 43.18, "#1565c0", "#0b3e7a", 0.3, 0.8)
    for (px, py, nm) in ((x + 1.97, y + 1.84, "IN−"), (x + 19.11, y + 1.84, "IN+"),
                         (x + 1.97, y + 41.34, "OUT−"), (x + 19.11, y + 41.34, "OUT+")):
        circle(px, py, 1.4, GOLD)
        circle(px, py, 0.6, "#3b2f17")
        text(px + (2.0 if px < x + 10 else -2.0), py + 0.6, nm, 1.4, "start" if px < x + 10 else "end",
             color="#e8f1ff")
    circle(x + 18.54, y + 6.6, 1.5, "#fff", "#0b3e7a")                       # the module's own M3 holes
    circle(x + 2.54, y + 36.58, 1.5, "#fff", "#0b3e7a")
    circle(x + 10.8, y + 6.6, 3.9, "#1a1a1a")                               # input capacitor
    rect(x + 10.0, y + 10.8, 9.5, 8.5, "#111")                              # LM2596 chip
    rect(x + 1.4, y + 21.1, 12.4, 12.4, "#2b2b2b", "#111", 0.2, 1.5)         # inductor
    circle(x + 7.6, y + 27.3, 3.8, "#3d3d3d")
    text(x + 7.6, y + 27.9, "33µH", 1.4, color="#aaa")
    rect(x + 15.2, y + 23.8, 4.7, 9.6, "#1e88e5", "#0d47a1", 0.2)           # trim pot
    circle(x + 17.5, y + 31.8, 0.7, GOLD)
    circle(x + 10.8, y + 37.4, 3.6, "#1a1a1a")                              # output capacitor


def zone(x, y, w, h, line1, line2=""):
    """Silkscreen zone frame with its title (labelled board only).

    @param x, y, w, h Frame in mm.  @param line1, line2 Title lines.  @return None.
    """
    rect(x, y, w, h, "none", SILK, 0.35)
    text(x + w / 2, y + 5.2, line1, 3.1, bold=True)
    if line2:
        text(x + w / 2, y + 9.2, line2, 2.6, bold=True)


def lm2596_h(x, y):
    """LM2596 buck module (43 x 21 mm) lying along x: input on the left end, output on the right end.

    @param x, y Top-left.  @return None.
    """
    rect(x, y, 43, 21, "#1565c0", "#0b3e7a", 0.3, 0.8)
    for (px, py, nm, anchor) in ((x + 2.5, y + 2.5, "IN+", "start"), (x + 2.5, y + 18.5, "IN−", "start"),
                                 (x + 40.5, y + 2.5, "OUT+", "end"), (x + 40.5, y + 18.5, "OUT−", "end")):
        circle(px, py, 1.4, GOLD)
        circle(px, py, 0.6, "#3b2f17")
        text(px + (2.0 if anchor == "start" else -2.0), py + 0.6, nm, 1.4, anchor, color="#e8f1ff")
    rect(x + 9.0, y + 4.5, 12.0, 12.0, "#2b2b2b", "#111", 0.2, 1.5)          # inductor
    circle(x + 15.0, y + 10.5, 3.8, "#3d3d3d")
    text(x + 15.0, y + 11.1, "33µH", 1.4, color="#aaa")
    rect(x + 24.0, y + 3.5, 4.5, 6.0, "#111")                               # LM2596 chip
    circle(x + 26.5, y + 15.0, 2.6, "#1a1a1a")                              # caps
    circle(x + 33.0, y + 6.5, 2.4, "#1a1a1a")
    rect(x + 31.0, y + 12.0, 5.0, 6.0, "#1e88e5", "#0d47a1", 0.2)           # trim pot
    circle(x + 32.2, y + 13.2, 0.7, GOLD)
    text(x + 21.5, y - 1.3, "BUCK LM2596 → 7.5 V", 2.0, bold=True)


def l298n(x, y):
    """L298N module (43 x 43 mm) on 4 standoffs: heatsink, terminals, input header.

    @param x, y Top-left.  @return None.
    """
    rect(x, y, 43, 43, "#c62828", "#7f1515", 0.3, 1.0)
    for sx, sy in ((x + 3, y + 3), (x + 40, y + 3), (x + 3, y + 40), (x + 40, y + 40)):
        standoff(sx, sy)
    rect(x + 11.5, y + 4.0, 20.0, 15.0, "#1c1c1c", "#000", 0.2, 0.4)        # heatsink with fins
    for k in range(9):
        rect(x + 12.5 + k * 2.15, y + 4.5, 1.1, 14.0, "#3a3a3a")
    rect(x + 14.5, y + 19.0, 14.0, 4.0, "#111")                              # L298N in Multiwatt15
    text(x + 21.5, y + 21.8, "L298N", 1.5, color="#bbb")
    for side_x, names in ((x + 1.0, ("OUT1", "OUT2")), (x + 34.0, ("OUT3", "OUT4"))):
        rect(side_x, y + 13.0, 8.0, 10.16, "#1e88e5", "#0d47a1", 0.25, 0.5)
        for k in range(2):
            circle(side_x + 4.0, y + 15.54 + k * 5.08, 1.4, "#c9ced1", "#7a8186", 0.2)
        text(side_x + 4.0, y + 26.0, "/".join(names), 1.3, color="#fff")
    rect(x + 4.0, y + 32.0, 15.24, 8.0, "#1e88e5", "#0d47a1", 0.25, 0.5)    # 12V GND 5V terminal
    for k, nm in enumerate(("12V", "GND", "5V")):
        circle(x + 6.54 + k * 5.08, y + 35.5, 1.4, "#c9ced1", "#7a8186", 0.2)
        text(x + 6.54 + k * 5.08, y + 30.8, nm, 1.3, color="#fff")
    for k, nm in enumerate(("ENA", "IN1", "IN2", "IN3", "IN4", "ENB")):      # input header
        rect(x + 22.0 + k * 2.54 - 0.32, y + 35.2, 0.64, 0.64, GOLD)
        text(x + 22.0 + k * 2.54, y + 39.4, nm, 1.0, color="#fff")
    rect(x + 20.7, y + 34.0, 15.24, 2.54, "none", "#000", 0.2)
    text(x + 21.5, y + 29.5, "L298N MODULE", 2.0, bold=True, color="#fff")


def hc05(x, y, label_dy=21.0):
    """HC-05 on its 6-pin socket (37 x 16 mm board, pins on the left end).

    @param x, y Top-left of the module board.  @param label_dy Label baseline below y.  @return None.
    """
    names = ["STATE", "RXD", "TXD", "GND", "VCC", "EN"]
    rect(x - 2.6, y + 1.1, 2.54, 6 * 2.54, "#111", "#000", 0.15)            # socket on the board
    rect(x, y, 37, 17.4, "#1565c0", "#0b3e7a", 0.3, 0.8)
    for k, nm in enumerate(names):
        py = y + 2.37 + k * 2.54
        rect(x - 1.65, py - 0.32, 0.64, 0.64, GOLD)
        text(x - 3.4, py + 0.5, nm, 1.4, "end")
    rect(x + 6.0, y + 2.0, 21.0, 13.4, "#2e7d32", "#1b5e20", 0.2, 0.4)      # radio board
    rect(x + 9.0, y + 5.0, 7.0, 7.0, "#151515")
    rect(x + 18.5, y + 6.0, 5.0, 5.0, "#151515")
    add(f'<path d="M {x + 28} {y + 3} h 7 v 2 h -6 v 2 h 6 v 2 h -6 v 2 h 6 v 2 h -6 v 2 h 7" fill="none" '
        f'stroke="{GOLD}" stroke-width="0.5"/>')                              # PCB antenna
    circle(x + 3.5, y + 3.0, 0.8, "#ff5252")
    text(x + 16.5, y + label_dy, "HC-05 BLUETOOTH", 2.2, bold=True)


def pcf8574(x, y):
    """PCF8574 I/O expander module (32 x 22 mm): I2C header on the left, P0-P7 + INT along the bottom.

    @param x, y Top-left.  @return None.
    """
    rect(x, y, 32, 22, "#1565c0", "#0b3e7a", 0.3, 0.8)
    for k, nm in enumerate(("GND", "VCC", "SDA", "SCL")):
        rect(x + 2.0 - 0.32, y + 4.0 + k * 2.54 - 0.32, 0.64, 0.64, GOLD)
        text(x + 3.4, y + 4.5 + k * 2.54, nm, 1.2, "start", color="#e8f1ff")
    rect(x + 11.0, y + 3.5, 10.0, 7.0, "#151515")
    text(x + 16.0, y + 7.6, "PCF8574", 1.3, color="#999")
    for k in range(3):
        rect(x + 24.5, y + 3.0 + k * 3.0, 4.5, 1.8, "#111")
        rect(x + 24.5, y + 3.0 + k * 3.0, 1.8, 1.8, "#ffd166")
    text(x + 26.7, y + 13.4, "A0–A2", 1.2, color="#e8f1ff")
    for k, nm in enumerate(("P0", "P1", "P2", "P3", "P4", "P5", "P6", "P7", "INT")):
        rect(x + 5.0 + k * 2.54 - 0.32, y + 18.5 - 0.32, 0.64, 0.64, GOLD)
        text(x + 5.0 + k * 2.54, y + 16.4, nm, 0.95, color="#e8f1ff")
    text(x + 16.0, y - 1.2, "PCF8574 (0x20)", 2.0, bold=True)


def fuse(x, y):
    """5 x 20 mm glass fuse in PCB clips, horizontal.

    @param x, y Top-left of the holder.  @return None.
    """
    rect(x, y, 23, 6.5, "#262626", "#000", 0.2, 0.6)
    rect(x + 1.5, y + 1.2, 3.5, 4.1, "#c0c4c8")
    rect(x + 18.0, y + 1.2, 3.5, 4.1, "#c0c4c8")
    rect(x + 4.0, y + 1.7, 15.0, 3.1, "#dfe9ef", "#9fb3c0", 0.15, 0.6)
    add(f'<line x1="{x + 4.5}" y1="{y + 3.25}" x2="{x + 18.5}" y2="{y + 3.25}" stroke="#777" stroke-width="0.25"/>')
    text(x + 11.5, y - 1.2, "F1 2 A", 2.0, bold=True)


# Numbered parts: (number, tag position on the board in mm, legend text). The numbers are picture labels only:
# the board itself carries no text (no silkscreen), so the parts pack tighter.
LEGEND = [
    (1, (115.2, 52.1), "12V IN screw (battery side): +, − (top to bottom)"),
    (2, (54.6, 39.0), "PWR SW screw: A, B (panel rocker)"),
    (3, (115.2, 63.3), "E-STOP screw: OUT, RET (NC loop in the motor 12 V)"),
    (4, (74.0, 38.7), "F1 2 A fuse"),
    (5, (28.5, 14.2), "C5 10 µF on 5V–GND"),
    (6, (38.0, 14.2), "R4 10k (top) / R5 4.7k: E-stop sense → A3"),
    (7, (5.0, 29.6), "LOAD CELL screw: E+, E−, S−, S+ (top to bottom)"),
    (8, (17.0, 25.0), "U2 LM358 (REF follower) + C2 100 nF under it"),
    (9, (31.0, 25.0), "U1 AD620 + C1 100 nF under it"),
    (10, (39.5, 21.6), "RG 180 Ω (AD620 gain)"),
    (11, (41.6, 35.2), "R3 16k + C3 1 µF film: filter → A1"),
    (12, (22.8, 38.8), "R1 2.2k / R2 1k: REF 1.56 V"),
    (13, (30.0, 51.25), "Arduino Nano on 2 × 15-pin sockets, USB → back panel"),
    (14, (15.1, 67.0), "TOP LIMIT screw: COM (← D3), NC (→ IN1)"),
    (15, (27.54, 67.0), "TO L298N signals header: ENA, IN1, IN2"),
    (16, (38.5, 67.6), "R6 (right) / R14 10k: IN1 / ENA pull-downs"),
    (17, (15.75, 80.0), "HC-SR04 JST: VCC, TRIG, ECHO, GND"),
    (18, (26.5, 80.0), "IR TOP JST: VCC, GND, OUT"),
    (19, (37.75, 80.0), "ENCODER JST: 5V, GND, A, B"),
    (20, (67.0, 9.7), "HC-05 on a 6-pin socket: STATE, RXD, TXD, GND, VCC, EN"),
    (21, (50.75, 26.0), "R10 1k / R11 2k: D9 → HC-05 RXD at 3.3 V"),
    (22, (59.75, 26.0), "R12 / R13 4.7k: encoder pull-ups"),
    (24, (17.1, 14.2), "SPARE header: D13, A0, A6, A7, GND"),
    (25, (102.8, 35.5), "PANEL I2C header: GND, VCC, SDA, SCL → HW-061 in the lid"),
    (26, (92.3, 35.5), "LCD I2C header: GND, VCC, SDA, SCL"),
    (30, (95.3, 41.0), "STOP header: D12, GND (NC contact)"),
    (31, (102.0, 41.0), "BUZZER header: D6, 5V, GND"),
    (32, (56.5, 67.5), "LM2596 buck 12 → 7.5 V (set before fitting)"),
    (33, (89.3, 67.5), "L298N module: motor wires to its OUT1 / OUT2"),
    (34, (115.2, 74.5), "MOTOR 12V screw: 12V, GND → L298N 12V / GND"),
    (35, (110.0, 41.6), "D1 1N5822 upright: battery reverse protection"),
]


def tag(x, y, n):
    """Picture-only callout: a yellow numbered dot on a part (not printed on the board).

    @param x, y Centre in mm.  @param n Number.  @return None.
    """
    circle(x, y, 1.9, "#ffd400", "#000", 0.25)
    add(f'<text x="{x}" y="{y + 0.75}" font-size="2.1" font-weight="bold" text-anchor="middle" fill="#000" '
        f'font-family="Segoe UI, Arial">{n}</text>')


def draw():
    """Draws the whole board (no silkscreen text, numbered callouts + legend) and writes the SVG.

    Board axes: u along the base (0 = back-panel side, W = mast side), v across it (0 = divider side).
    @return Path of the SVG.
    """
    rect(0, 0, W, H, BOARD, "#0f4d24", 0.6, 3.0)
    for hx, hy in HOLES:
        mounting_hole(hx, hy)

    # right (mast) edge: battery in, E-stop loop, supply to the L298N; the battery sits in the bay beside it
    screw(111.8, 47.0, 2, True, ["+", "−"], entry_right=True)       # 12V IN
    screw(111.8, 58.2, 2, True, ["OUT", "RET"], entry_right=True)   # E-STOP
    screw(111.8, 69.4, 2, True, ["12V", "GND"], entry_right=True)   # MOTOR 12V (to the L298N)
    circle(110.0, 41.6, 2.7, "#1a1a1a", "#000", 0.2)                # D1, standing up
    pad(115.1, 41.6)
    add('<line x1="110" y1="41.6" x2="115.1" y2="41.6" stroke="#b9b9b9" stroke-width="0.6"/>')
    fuse(62.5, 35.4)
    screw(49.5, 34.6, 2, False, ["A", "B"])                # PWR SW, right above the LM2596 input

    # back column: analog front end, Nano, field connectors
    header(12.0, 14.2, 5, [])                               # SPARE
    electrolytic(28.5, 14.2, "C5", "10µF")
    resistor(33.0, 12.0, False, "", "", "none")             # R4
    resistor(33.0, 16.2, False, "", "", "none")             # R5
    screw(1.0, 19.5, 4, True, ["E+", "E−", "S−", "S+"])    # LOAD CELL
    dip8(17.0, 25.0, "LM358", "U2")
    dip8(31.0, 25.0, "AD620", "U1")
    resistor(39.5, 19.8, True, "", "", "none")              # RG
    resistor(43.2, 19.8, True, "", "", "none")              # R3
    ceramic(17.0, 32.3, "C2", "100n", "none")
    ceramic(31.0, 32.3, "C1", "100n", "none")
    film(39.3, 31.5, "C3", "1µF")
    resistor(11.5, 38.8, False, "", "", "none")             # R1
    resistor(24.0, 38.8, False, "", "", "none")             # R2
    nano_h(1.5, 42.0)
    screw(10.0, 63.0, 2, False, ["COM", "NC"])             # TOP LIMIT
    header(25.0, 67.0, 3, [])                               # TO L298N signals
    resistor(40.5, 62.5, True, "", "", "none")              # R6
    resistor(36.5, 62.5, True, "", "", "none")              # R14
    header(12.0, 80.0, 4, [], pitch=2.5, color="#ece6d6")   # HC-SR04
    header(24.0, 80.0, 3, [], pitch=2.5, color="#ece6d6")   # IR TOP
    header(34.0, 80.0, 4, [], pitch=2.5, color="#ece6d6")   # ENCODER

    # middle / mast side: Bluetooth, panel interface, power modules
    hc05(48.6, 1.0)
    for ux in (49.0, 52.5, 58.0, 61.5):                     # R10 R11 · R12 R13
        resistor(ux, 21.0, True, "", "", "none")
    for ux in (88.5, 99.0):                                 # LCD I2C, PANEL I2C (HW-061 in the lid)
        header(ux, 35.5, 4, [])
    header(94.0, 41.0, 2, [])                               # STOP
    header(99.5, 41.0, 3, [])                               # BUZZER
    lm2596(46.0, 46.0)
    l298n(67.8, 46.0)

    for n, (x, y), _ in LEGEND:
        tag(x, y, n)

    lx = OX + W * S + 40
    legend = "".join(
        f'<text x="{lx}" y="{OY + 8 + 23.6 * k}" font-size="15" fill="#333" font-family="Segoe UI, Arial">'
        f'<tspan font-weight="bold">{n}</tspan>  {s}</text>' for k, (n, _, s) in enumerate(LEGEND))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_W}" height="{CANVAS_H}" '
           f'viewBox="0 0 {CANVAS_W} {CANVAS_H}">'
           f'<rect width="100%" height="100%" fill="#f2f2ee"/>'
           f'<text x="{CANVAS_W / 2}" y="46" font-size="32" font-weight="bold" text-anchor="middle" '
           f'font-family="Segoe UI, Arial" fill="#222">Crane Overload: controller board (Arduino Nano), '
           f'{W:.0f} × {H:.0f} mm</text>'
           f'<text x="{CANVAS_W / 2}" y="76" font-size="18" text-anchor="middle" font-family="Segoe UI, Arial" '
           f'fill="#c62828" font-weight="bold">OLD PLAN, do not wire from it: + / − and other pin orders differ on the real '
           f'board. Use hardware/crane_controller/board-top.png and docs/exp/09.</text>'
           f'<g transform="translate({OX},{OY}) scale({S})">' + "".join(parts) + '</g>' + legend +
           f'<g font-family="Segoe UI, Arial" font-size="16" fill="#444">'
           f'<text x="{OX}" y="{OY + H * S + 40}">Pin order of every connector = as listed, left to right '
           f'(top to bottom for 1, 3, 7 and 34). Modules plug in. Traces not drawn: connections = full-crane wiring.'
           f'</text>'
           f'<text x="{OX}" y="{OY + H * S + 66}">Drops flat through the 180 × 100 panel opening; 4 × M3 on 10 mm '
           f'standoffs in the holes already in the bottom plate (110 × 80, one in each corner). Pin map unchanged '
           f'from the Uno. Spare: D13, A0, A6, A7.</text>'
           f'<text x="{OX}" y="{OY + H * S + 92}">Power: 12V IN → D1 → F1 → PWR SW → LM2596 (7.5 V) → Nano VIN, and → '
           f'E-STOP (NC) → MOTOR 12V → L298N. Motor wires straight to the L298N OUT1 / OUT2, 100 nF soldered '
           f'across the motor.</text></g>'
           '</svg>')
    path = OUT / "pcb-layout-nano.svg"
    path.write_text(svg, encoding="utf-8")
    print("wrote", path)
    return path


def draw_labelled():
    """Draws the earlier 168 x 90 board with all its silkscreen text (zones, connector and pin names) and writes
    the SVG `pcb-layout-nano-labelled.svg`, kept next to the text-free 120 x 90 board.

    Board axes: u along the base (0 = back-panel side, LW = mast side), v across it (0 = divider side).
    @return (path of the SVG, canvas width, canvas height).
    """
    global show_silk
    parts.clear()
    show_silk = True
    rect(0, 0, LW, LH, BOARD, "#0f4d24", 0.6, 3.0)
    rect(1.2, 1.2, LW - 2.4, LH - 2.4, "none", "#2a8f4b", 0.3, 2.4)
    for hx, hy in LHOLES:
        mounting_hole(hx, hy)
    text(17.0, 85.6, "CRANE OVERLOAD v2", 1.8, "start", bold=True)
    text(17.0, 88.0, "NANO CARRIER · MCT332s · 2026", 1.4, "start")

    # ------------------------------------------------------------------ back edge: power in + MCU
    header(20.0, 5.5, 5, ["D13", "A0", "A6", "A7", "GND"], "SPARE", below=True)
    screw(33.5, 1.5, 2, False, ["OUT", "RET"], "E-STOP", title_side="bottom")
    screw(1.0, 15.0, 2, True, ["+", "−"], "12V IN")
    fuse(14.0, 18.5)
    electrolytic(41.5, 21.0, "C5", "10µF")
    screw(1.0, 28.5, 2, True, ["A", "B"], "PWR SW")
    resistor(15.0, 30.0, False, "", "", "none")
    resistor(15.0, 34.0, False, "", "", "none")
    text(27.4, 30.7, "R4 10k", 1.6, "start")
    text(27.4, 34.7, "R5 4.7k", 1.6, "start")
    text(36.8, 32.7, "SENSE → A3", 1.3, "start")
    lm2596_h(1.5, 40.5)
    nano_h(1.5, 63.0)

    # ------------------------------------------------------------------ zone 1: analog load cell
    zone(47, 1, 54, 44, "ZONE 1: ANALOG LOAD CELL", "(AD620 + LM358)")
    text(51.0, 13.4, "→ A1", 1.3)
    resistor(51.0, 15.0, True, "", "", "none")
    text(51.0, 28.3, "R3 16k", 1.5)
    film(49.0, 31.0, "C3", "1µF")
    dip8(63.0, 21.0, "LM358", "U2 LM358")
    ceramic(63.0, 30.5, "C2", "100n", "bottom")
    dip8(77.0, 21.0, "AD620", "U1 AD620")
    ceramic(77.0, 30.5, "C1", "100n", "bottom")
    resistor(86.0, 15.0, True, "", "", "none")
    text(86.0, 28.5, "RG", 1.6, bold=True)
    text(86.0, 30.6, "180Ω", 1.4)
    screw(89.0, 14.0, 4, True, ["E+", "E−", "S−", "S+"], "LOAD CELL")
    resistor(55.0, 40.0, False, "", "", "none")
    resistor(68.0, 40.0, False, "", "", "none")
    text(66.6, 43.6, "R1 2.2k · R2 1k → REF 1.56 V", 1.3)

    # ------------------------------------------------------------------ zone 4: sensors + Bluetooth
    zone(48, 47, 70, 42, "ZONE 4: SENSORS + BLUETOOTH")
    hc05(56.0, 54.0, label_dy=19.8)
    for ux, ref, val in ((97.0, "R10/R11", "1k / 2k"), (106.0, "R12/R13", "4.7k")):
        resistor(ux, 55.0, True, "", "", "none")
        resistor(ux + 3.5, 55.0, True, "", "", "none")
        text(ux + 1.75, 68.5, ref, 1.4, bold=True)
        text(ux + 1.75, 70.5, val, 1.3)
    resistor(114.0, 55.0, True, "", "", "none")
    text(114.0, 68.5, "R6", 1.4, bold=True)
    text(114.0, 70.5, "10k", 1.3)
    text(114.0, 72.4, "IN1 ↓", 1.2)
    header(53.0, 81.0, 4, ["VCC", "TRIG", "ECHO", "GND"], "HC-SR04", pitch=2.5, color="#ece6d6")
    header(66.0, 81.0, 3, ["VCC", "GND", "OUT"], "IR TOP", pitch=2.5, color="#ece6d6")
    header(76.0, 81.0, 4, ["5V", "GND", "A", "B"], "ENCODER", pitch=2.5, color="#ece6d6")
    screw(88.0, 77.0, 2, False, ["COM", "NC"], "TOP LIMIT")
    header(102.0, 81.0, 5, ["12V", "GND", "ENA", "IN1", "IN2"], "TO L298N", below=True)

    # ------------------------------------------------------------------ zone 3: control panel (under the E-stop:
    # only low parts)
    zone(103, 1, 64, 44, "")
    text(147.0, 6.2, "ZONE 3: CONTROL PANEL", 2.8, bold=True)
    pcf8574(104.0, 12.0)
    header(154.0, 15.0, 4, ["GND", "VCC", "SDA", "SCL"], "LCD I2C", below=True)
    header(154.0, 26.0, 4, ["LIFT", "LOWR", "RST", "GND"], "BUTTONS", below=True)
    header(154.0, 37.0, 4, ["5V", "GRN", "AMB", "RED"], "LEDs", below=True)
    for k in range(3):
        resistor(140.0 + 3.5 * k, 26.0, True, "", "", "none")
    text(143.5, 39.5, "R7–R9 330Ω", 1.4)
    header(106.0, 39.5, 2, ["P3", "GND"], "KEY", below=True)
    header(112.5, 39.5, 2, ["D12", "GND"], "STOP", below=True)
    header(119.0, 39.5, 3, ["D6", "5V", "GND"], "BUZZER", below=True)

    # ------------------------------------------------------------------ zone 2: motor driver (under the MODE key)
    text(121.8, 66.0, "ZONE 2: MOTOR", 2.4, bold=True, rotate=-90)
    l298n(124.5, 46.5)

    cw, ch = int(OX * 2 + LW * S), int(OY + LH * S + 175)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" '
           f'viewBox="0 0 {cw} {ch}">'
           f'<rect width="100%" height="100%" fill="#f2f2ee"/>'
           f'<text x="{cw / 2}" y="46" font-size="34" font-weight="bold" text-anchor="middle" '
           f'font-family="Segoe UI, Arial" fill="#222">Crane Overload: controller board (Arduino Nano), '
           f'{LW:.0f} × {LH:.0f} mm</text>'
           f'<text x="{cw / 2}" y="78" font-size="19" text-anchor="middle" font-family="Segoe UI, Arial" '
           f'fill="#555">Top view, to scale. Left edge = back panel (12 V jack, USB), right edge = mast side. '
           f'Modules plug in. Traces not drawn: connections = full-crane wiring.</text>'
           f'<g transform="translate({OX},{OY}) scale({S})">' + "".join(parts) + '</g>'
           f'<g font-family="Segoe UI, Arial" font-size="17" fill="#444">'
           f'<text x="{OX}" y="{OY + LH * S + 58}">Drops flat through the 180 × 100 panel opening (no tilting, '
           f'nothing under the top plate). 4 × M3 on 10 mm standoffs in the holes already in the bottom plate '
           f'(110 × 80).</text>'
           f'<text x="{OX}" y="{OY + LH * S + 86}">Pin map unchanged from the Uno: D2 IN2 · D3 IN1 via TOP LIMIT · '
           f'D4 TRIG · D5 ENA · D6 buzzer · D7/D10 encoder · D8/D9 HC-05 · D11 ECHO · D12 STOP · A1 load cell · '
           f'A2 IR · A3 E-stop sense · A4/A5 I2C.</text>'
           f'<text x="{OX}" y="{OY + LH * S + 114}">Power: 12V IN → F1 → PWR SW → LM2596 (7.5 V) → Nano VIN, and → '
           f'E-STOP (NC) → L298N 12V. C5 10 µF on 5V–GND. Spare: D13, A0, A6, A7.</text>'
           f'<text x="{OX}" y="{OY + LH * S + 142}">Motor wires go straight to the L298N OUT1 / OUT2, with the 100 nF '
           f'soldered across the motor terminals. Under the E-stop (top right) only low parts; the L298N sits under '
           f'the MODE key.</text></g>'
           '</svg>')
    show_silk = False
    path = OUT / "pcb-layout-nano-labelled.svg"
    path.write_text(svg, encoding="utf-8")
    print("wrote", path)
    return path, cw, ch


def draw_fit():
    """Draws how the board sits in the base: top view of the electronics bay and a side section with heights.

    All values from `mechanical/design/crane-structure-3d.html` (base 450 x 300 x 100, 7 mm MDF). Part heights are
    typical values: check them against the real parts.
    @return Path of the SVG.
    """
    g = []
    sc = 3.0
    tx, tz = 150 + 305 * sc, 110 + 155 * sc          # top view: base (x, z) -> px

    def T(x, z):
        """Top view point in px.  @param x, z Base coordinates (mm).  @return (px, py)."""
        return tx + x * sc, tz + z * sc

    def trect(x0, x1, z0, z1, fill, stroke="none", sw=1.0, dash="", op=1.0):
        """Top view rectangle.  @param x0, x1, z0, z1 Extent (mm).  @param fill, stroke, sw, dash, op Style.
        @return None."""
        (a, b), (c, d) = T(x0, z0), T(x1, z1)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        g.append(f'<rect x="{a}" y="{b}" width="{c - a}" height="{d - b}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="{sw}" opacity="{op}"{da}/>')

    def tcirc(x, z, r, fill, stroke="none", sw=1.0, dash=""):
        """Top view circle.  @param x, z Centre (mm).  @param r Radius (mm).  @param fill, stroke, sw, dash Style.
        @return None."""
        a, b = T(x, z)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        g.append(f'<circle cx="{a}" cy="{b}" r="{r * sc}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{da}/>')

    def lbl(px, py, s, size=14, color="#333", anchor="middle", bold=False):
        """Text in px.  @param px, py Position.  @param s Text.  @param size, color, anchor, bold Style.
        @return None."""
        w = ' font-weight="bold"' if bold else ""
        g.append(f'<text x="{px}" y="{py}" font-size="{size}" fill="{color}" text-anchor="{anchor}" '
                 f'font-family="Segoe UI, Arial"{w}>{s}</text>')

    def dim(p1, p2, s, off=(0, -8), color="#c62828"):
        """Dimension line with arrows and a label.  @param p1, p2 Ends (px).  @param s Label.
        @param off Label offset (px).  @param color Colour.  @return None."""
        g.append(f'<line x1="{p1[0]}" y1="{p1[1]}" x2="{p2[0]}" y2="{p2[1]}" stroke="{color}" stroke-width="1.6" '
                 f'marker-start="url(#ar)" marker-end="url(#ar)"/>')
        lbl((p1[0] + p2[0]) / 2 + off[0], (p1[1] + p2[1]) / 2 + off[1], s, 13, color, bold=True)

    MDF, RIB = "#e3c79c", "#b98c55"
    # ------------------------------------------------------------------ top view
    lbl(T(-155, -155)[0], 100, "TOP VIEW of the base, electronics end (top plate and panel see-through)", 18,
        "#222", bold=True)
    trect(-300, -5, -150, 150, MDF, "#8a6a40", 1.5)
    for x0, x1, z0, z1 in ((-293, -286, -136, 136), (-32, -25, -136, 136), (-300, -5, -143, -136),
                           (-300, -5, 136, 143), (-286, -32, -3.5, 3.5)):
        trect(x0, x1, z0, z1, RIB)
    trect(-25, -5, -25, 25, "#9c7446")
    lbl(*T(-15, 4), "mast", 12, "#fff")
    lbl(*T(-155, -70), "counterweight side (behind the divider rib)", 14, "#6d4c2a")
    trect(-286, -32, 3.5, 136, "#fff7e6", "none", op=0.9)                       # electronics bay
    trect(-280, -80, 20, 140, "none", "#5c6bc0", 1.6, "3 4")                     # panel (200 x 120)
    trect(-270, -90, 30, 130, "none", "#e65100", 2.2, "9 5")                     # opening (180 x 100)
    # the board and its main parts
    trect(BX0, BX0 + W, BZ0, BZ0 + H, BOARD, "#0f4d24", 1.5)
    for ux, vz, w_, h_, col, name in ((1.5, 42, 43.2, 18.5, "#0d5aa7", "Nano"),
                                      (67.8, 46, 43, 43, "#c62828", "L298N"),
                                      (46, 46, 21, 43, "#1565c0", "LM2596"), (48.6, 1, 37, 17.4, "#1565c0", "HC-05"),
                                      (1, 19.5, 44, 21, "none", "")):
        trect(BX0 + ux, BX0 + ux + w_, BZ0 + vz, BZ0 + vz + h_, col, "#ffffff88" if col == "none" else "none", 1)
        if name:
            lbl(*T(BX0 + ux + w_ / 2, BZ0 + vz + h_ / 2 + 1.5), name, 12, "#fff", bold=True)
    lbl(*T(BX0 + 25, BZ0 + 31), "analog", 12, "#fff")
    # battery space beside the board, with the lead to 12V IN on the board's right edge
    trect(BAT_X0, BAT_X1, BAT_Z0, BAT_Z1, "#cfd8dc", "#37474f", 1.6, "7 4", 0.75)
    lbl(*T((BAT_X0 + BAT_X1) / 2, 104), "BATTERY SPACE", 14, "#263238", bold=True)
    lbl(*T((BAT_X0 + BAT_X1) / 2, 110), f"max {BAT_X1 - BAT_X0:.0f} × {BAT_Z1 - BAT_Z0:.0f}, {BAT_H:.0f} high", 12,
        "#263238")
    for k, col in enumerate(("#d50000", "#111")):
        (a, b), (c, d) = T(BX0 + W, BZ0 + 49.5 + 5.08 * k), T(BAT_X0, BZ0 + 49.5 + 5.08 * k)
        g.append(f'<line x1="{a}" y1="{b}" x2="{c}" y2="{d}" stroke="{col}" stroke-width="4"/>')
    trect(BX0 + 111.8, BX0 + 119.8, BZ0 + 47, BZ0 + 57.2, "#3aa85a", "#fff", 1)
    for hx, hy in HOLES:
        tcirc(BX0 + hx, BZ0 + hy, 2.6, "#d4a64a")
    # panel parts seen through (they hang below the panel)
    tcirc(-105, 48.75, 14, "#ffffff55", "#c62828", 1.6, "4 3")
    lbl(*T(-105, 51), "E-STOP", 11, "#c62828", bold=True)
    for xb in (-252.5, -217.5, -182.5, -147.5):
        tcirc(xb, 95, 8, "none", "#eceff1", 1.4, "3 3")
    tcirc(-110, 95, 9, "none", "#eceff1", 1.4, "3 3")
    trect(-267, -195, 34, 59, "none", "#ffffff", 1.2, "3 3")
    lbl(*T(-231, 49), "LCD", 12, "#ffffff", bold=True)
    tcirc(-60, 60, 7, "#222")
    lbl(*T(-60, 77), "cable grommet", 12, "#222", bold=True)
    # back rib: DC jack and USB socket, and the USB lead to the Nano
    trect(-299, -286, 55, 65, "#222")
    trect(-299, -280, 79, 91, "#90a4ae", "#455a64", 1)
    lbl(T(-302, 60)[0], T(-302, 60)[1] + 4, "12 V jack", 12, "#222", "end")
    lbl(T(-302, 85)[0], T(-302, 85)[1] + 4, "USB socket", 12, "#1565c0", "end", True)
    a, b = T(-280, 85)
    c, d = T(BX0 + 0.0, BZ0 + 51.25)
    g.append(f'<path d="M {a} {b} C {a + 40} {b - 10}, {c - 50} {d + 30}, {c} {d}" fill="none" stroke="#1e88e5" '
             f'stroke-width="5" stroke-linecap="round"/>')
    lbl((a + c) / 2 - 8, (b + d) / 2 + 30, "USB lead", 12, "#1565c0", bold=True)
    # dimensions
    dim(T(-286, 146), T(-32, 146), "bay 254", (0, 18))
    dim(T(BX0, 30), T(BX0 + W, 30), f"board {W:.0f}", (60, -6), "#1b5e20")
    dim(T(-286, 20), T(BX0, 20), "31", (0, -6))
    dim(T(BX0 + W, 20), T(-32, 20), "103", (0, -6))
    dim(T(-270, 133), T(BX0, 133), "15", (0, 22), "#e65100")
    dim(T(BX0 + W, 133), T(-90, 133), "45", (0, 22), "#e65100")
    dim(T(-318, 3.5), T(-318, 136), "bay 132.5", (-38, 150))
    dim(T(-20, BZ0), T(-20, BZ0 + H), f"board {H:.0f}", (30, 0), "#1b5e20")
    for k, line in enumerate((
            "Dashed outlines: control panel 200 × 120 (blue), its opening in the top plate 180 × 100 (orange), "
            "parts hanging from the panel (E-stop red, LCD, buttons / key grey).",
            "Gold dots: the 4 standoff holes already in the bottom plate (x −250 / −140, z 40 / 120). "
            "Blue line: USB lead from the back-panel socket to the Nano.")):
        lbl(*T(-300, 172 + 7 * k), line, 13, "#333", "start")

    # ------------------------------------------------------------------ side section
    sx, sy, ss = 150 + 305 * sc + 70, 190.0, 3.0     # section: base (x, y) -> px; y up
    ox = sx + 305 * ss

    def Sp(x, y):
        """Section point in px.  @param x, y Base x and height (mm).  @return (px, py)."""
        return ox + x * ss, sy + (110 - y) * ss

    def srect(x0, x1, y0, y1, fill, stroke="none", sw=1.0, dash=""):
        """Section rectangle.  @param x0, x1, y0, y1 Extent (mm).  @param fill, stroke, sw, dash Style.
        @return None."""
        (a, b), (c, d) = Sp(x0, y1), Sp(x1, y0)
        da = f' stroke-dasharray="{dash}"' if dash else ""
        g.append(f'<rect x="{a}" y="{b}" width="{c - a}" height="{d - b}" fill="{fill}" stroke="{stroke}" '
                 f'stroke-width="{sw}"{da}/>')

    lbl(Sp(-155, 0)[0], 100, "SIDE SECTION (heights above the table; panel parts hang from the panel)", 18, "#222",
        bold=True)
    srect(-300, -5, 0, 7, MDF, "#8a6a40")
    srect(-300, -270, 93, 100, MDF, "#8a6a40")
    srect(-90, -5, 93, 100, MDF, "#8a6a40")
    srect(-293, -286, 7, 93, RIB)
    srect(-32, -25, 7, 93, RIB)
    srect(-280, -80, 100, 103, "#c5cae9", "#5c6bc0")
    lbl(*Sp(-180, 106), "control panel (3 mm MDF)", 12, "#3949ab")
    srect(-293, -286, 34, 45, "#90a4ae")
    lbl(*Sp(-262, 48), "USB socket", 11, "#1565c0", "middle", True)
    for xs in (BX0 + HOLES[0][0], BX0 + HOLES[1][0]):
        srect(xs - 2.5, xs + 2.5, 7, 17, "#d4a64a")
    srect(BX0, BX0 + W, 17, 18.6, BOARD)
    # back to front: parts further from the viewer first, so the low ones in front stay readable
    for x0, x1, top, name, ly in ((BX0 + 48.6, BX0 + 85.6, 31, "", 0),
                                  (BX0 + 11, BX0 + 37, 27, "", 0),
                                  (BX0 + 1.5, BX0 + 44.7, 30, "Nano", 23.0),
                                  (BX0 + 46, BX0 + 67, 33.6, "LM2596", 23.5),
                                  (BX0 + 67.8, BX0 + 110.8, 46.6, "L298N", 32.0)):
        srect(x0, x1, 18.6, top, "#0d5aa7" if name == "Nano" else "#37474f", "#000", 0.5)
        if name:
            lbl(*Sp((x0 + x1) / 2, ly), name, 10, "#fff")
    lbl(*Sp(BX0 + 60, 9), "behind: AD620 / LM358, HC-05 (all lower)", 11, "#455a64")
    srect(BAT_X0, BAT_X1, 7, 7 + BAT_H, "#cfd8dc", "#37474f", 1.4, "7 4")
    lbl(*Sp((BAT_X0 + BAT_X1) / 2, 25), "battery space", 12, "#263238", bold=True)
    for xb in (-252.5, -217.5, -182.5, -147.5):
        srect(xb - 8, xb + 8, 70, 100, "#cfd8dc", "#455a64", 1, "3 3")
    srect(-267, -195, 75, 100, "#dcedc8", "#558b2f", 1, "3 3")
    srect(-119, -101, 65, 100, "#cfd8dc", "#455a64", 1, "3 3")
    lbl(*Sp(-110, 89), "key", 10, "#37474f")
    srect(-119, -91, 55, 100, "#ef9a9aaa", "#c62828", 1.2, "4 3")
    lbl(*Sp(-105, 62), "E-STOP", 11, "#b71c1c", bold=True)
    lbl(*Sp(-231, 86), "LCD", 11, "#33691e")
    lbl(*Sp(-185, 86), "buttons", 11, "#37474f")
    a, b = Sp(-286, 39.5)
    c, d = Sp(BX0 - 1.8, 24.3)
    g.append(f'<path d="M {a} {b} C {a + 25} {b}, {c - 25} {d}, {c} {d}" fill="none" stroke="#1e88e5" '
             f'stroke-width="5" stroke-linecap="round"/>')
    dim(Sp(-150, 46.6), Sp(-150, 70), "23", (16, 4))
    dim(Sp(-128, 18.6), Sp(-128, 93), "74", (-14, 4))
    dim(Sp(-275, 7), Sp(-275, 17), "10", (-16, 4))
    lbl(*Sp(-155, -10), "standoffs 10 mm · board top 18.6 · L298N top ≈ 47 · buttons bottom ≈ 70 · "
        "E-stop and MODE key are past the board's mast end", 12, "#333")

    # ------------------------------------------------------------------ notes
    nx, ny = sx, sy + 125 * ss + 30
    notes = [
        "How it fits (from the 3D design, base 450 × 300 × 100, 7 mm MDF, glued):",
        f"• Bay inside: 254 × 132.5 mm, 86 mm high. The board is {W:.0f} × {H:.0f}, smaller than the 180 × 100 panel",
        "   opening, so it drops straight in flat: no tilting, nothing under the top plate, all of it reachable.",
        "• Fixing: 4 × M3 bolts up through the holes already in the bottom plate (110 × 80) into 10 mm standoffs,",
        "   then 4 × M3 screws from above. Clear of the opening: 15 mm back, 45 mm mast end, 5 mm each side.",
        f"• Battery: beside the board, on the bottom plate, max {BAT_X1 - BAT_X0:.0f} × {BAT_Z1 - BAT_Z0:.0f} × "
        f"{BAT_H:.0f} mm, leads to 12V IN on the board's right",
        "   edge. Put it in before the board. It stays ≈ 8 mm below the E-stop. Fix it with a strap.",
        "• No board parts under the E-stop or the MODE key; the tallest part, the L298N,",
        "   has ≈ 23 mm under the buttons. Panel harness: plug in, then screw the panel on (4 × M3).",
        "• Motor wires go straight to the L298N OUT1 / OUT2; the 100 nF is soldered across the motor terminals.",
        "Upload from the lab:",
        "• Laptop USB-A → USB-B cable into the back-panel socket. Inside: a 20–30 cm panel-mount USB-B →",
        "   Mini-B extension (USB-C / Micro if your Nano has that) plugged into the Nano at the back edge.",
        "• No socket fitted: unscrew the panel and plug the cable straight into the Nano (USB faces the back).",
    ]
    for k, line in enumerate(notes):
        lbl(nx, ny + 22 * k, line, 15 if not line.startswith(("How", "Upload")) else 16,
            "#222" if line.startswith(("How", "Upload")) else "#444", "start", line.startswith(("How", "Upload")))

    cw, ch = int(ox + 2 * ss + 40), int(max(T(0, 186)[1], ny + 22 * len(notes)) + 30)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{cw}" height="{ch}" viewBox="0 0 {cw} {ch}">'
           f'<defs><marker id="ar" markerWidth="8" markerHeight="8" refX="4" refY="4" orient="auto-start-reverse">'
           f'<path d="M0,0 L8,4 L0,8 z" fill="context-stroke"/></marker></defs>'
           f'<rect width="100%" height="100%" fill="#f7f7f5"/>'
           f'<text x="{cw / 2}" y="46" font-size="32" font-weight="bold" text-anchor="middle" '
           f'font-family="Segoe UI, Arial" fill="#222">Controller board in the base: fit, clearances and USB access'
           f'</text>' + "".join(g) + '</svg>')
    path = OUT / "pcb-fit-base-box.svg"
    path.write_text(svg, encoding="utf-8")
    print("wrote", path)
    return path, cw, ch

if __name__ == "__main__":
    svg_path = draw()
    render_png(svg_path, OUT / "pcb-layout-nano.png", CANVAS_W, CANVAS_H, px=3760)
    lab_path, lab_w, lab_h = draw_labelled()
    render_png(lab_path, OUT / "pcb-layout-nano-labelled.png", lab_w, lab_h, px=3760)
    fit_path, fit_w, fit_h = draw_fit()
    render_png(fit_path, OUT / "pcb-fit-base-box.png", fit_w, fit_h, px=fit_w * 2)
