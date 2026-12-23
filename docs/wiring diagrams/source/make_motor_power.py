"""Draws the motor + motor power wiring (full-crane pin map, Simscuit design 20-12-2026) as SVG and PNG.

Run:  python "docs/wiring diagrams/source/make_motor_power.py"
Writes docs/wiring diagrams/motor-power-L298N-wiring.svg and, if Microsoft Edge or Chrome is installed, the .png
(rendered headless at 3200 px wide, like load-cell-AD620-wiring.png). Uses the helpers in make_diagrams.py.
"""

from make_diagrams import (BLACK, BLUE, GREEN, GREY, ORANGE, PART_FILL, RED, TEAL, UNO_FILL, WHITE, YELLOW,
                           Svg)

NAME = "motor-power-L298N-wiring"
W, H = 2400, 1910


def fuse(s, cx, cy, label):
    """Draws a fuse body centred on (cx, cy) over a horizontal wire, with its label above.

    @param s Svg canvas.  @param cx, cy Centre.  @param label Text above.  @return None.
    """
    s.parts.append(f'<rect x="{cx - 30}" y="{cy - 13}" width="60" height="26" rx="6" fill="#ffffff" '
                   f'stroke="#111" stroke-width="3"/>')
    s.parts.append(f'<line x1="{cx - 30}" y1="{cy}" x2="{cx + 30}" y2="{cy}" stroke="#111" stroke-width="2"/>')
    s.text(cx, cy - 24, label, 17, "#222", bold=True, anchor="middle")


def diode(s, cx, cy, label):
    """Draws a diode centred on (cx, cy) over a horizontal wire: anode left, cathode (stripe) right.

    @param s Svg canvas.  @param cx, cy Centre.  @param label Text above.  @return None.
    """
    s.parts.append(f'<polygon points="{cx - 14},{cy - 15} {cx - 14},{cy + 15} {cx + 12},{cy}" fill="#ffffff" '
                   f'stroke="#111" stroke-width="3"/>')
    s.parts.append(f'<line x1="{cx + 14}" y1="{cy - 16}" x2="{cx + 14}" y2="{cy + 16}" stroke="#111" '
                   f'stroke-width="5"/>')
    s.text(cx, cy - 24, label, 17, "#222", bold=True, anchor="middle")


def capacitor_v(s, x, cy, label, note=""):
    """Draws a capacitor on a vertical wire at (x, cy): two plates with a gap.

    @param s Svg canvas.  @param x Wire x.  @param cy Centre.  @param label Value.  @param note Second line.
    @return None.
    """
    s.parts.append(f'<rect x="{x - 8}" y="{cy - 9}" width="16" height="18" fill="#f7f7f5"/>')
    for yy in (cy - 8, cy + 8):
        s.parts.append(f'<line x1="{x - 24}" y1="{yy}" x2="{x + 24}" y2="{yy}" stroke="#111" stroke-width="5"/>')
    s.text(x - 32, cy + 6, label, 18, "#5d4037", bold=True, anchor="end")
    if note:
        s.text(x - 32, cy + 28, note, 15, "#666", anchor="end")


def draw():
    """Builds the diagram and returns the Svg canvas.

    @return Svg with every part, wire and the connection list.
    """
    s = Svg(W, H, "Motor + motor power: 12 V → E-STOP → L298N → GA25-370, encoder → Arduino Uno",
            "Pins from the Simscuit design (ENA on D5). Every ground symbol joins the Uno GND and the L298N GND "
            "(star point); every 5V arrow is the Uno 5V pin. Motor current never flows through the Uno.")

    # ---------------------------------------------------------------- 12 V battery, D1, fuse, power switch, E-stop
    s.block(60, 110, 270, 190, "12 V battery", "2000 mAh", "#5d4037", name_at="middle")
    s.pin(330, 150, "−", "right")
    s.pin(330, 260, "+", "right")
    s.wire([(342, 150), (1120, 150), (1120, 860)], BLACK)          # 12 V − straight to the L298N GND
    s.text(600, 136, "12 V −  →  L298N GND (star point)", 17, "#333", halo=True)
    s.wire([(342, 260), (980, 260), (980, 860)], RED)              # 12 V +
    diode(s, 388, 260, "D1 1N5822")
    fuse(s, 495, 260, "2 A fuse")
    s.switch(555, 260, "Power switch")
    s.dot(640, 260)
    s.switch(760, 260, "E-STOP (NC)", nc=True)
    s.text(968, 720, "12 V after E-STOP", 18, RED, bold=True, anchor="end", halo=True)

    # ---------------------------------------------------------------- LM2596 buck -> Uno VIN
    s.wire([(640, 260), (640, 420), (372, 420)], RED)
    s.block(60, 380, 300, 160, "LM2596", "set OUT = 7.5 V first", "#1f5f2a", name_at="top")
    s.pin(360, 420, "IN+", "right")
    s.pin(360, 500, "IN−", "right")
    s.wire([(372, 500), (420, 500)], BLACK, 4)
    s.gnd(420, 500)
    s.pin(110, 540, "OUT−", "bottom")
    s.pin(230, 540, "OUT+", "bottom")
    s.wire([(110, 552), (110, 608)], BLACK)
    s.wire([(230, 552), (230, 608)], RED)
    s.text(242, 590, "7.5 V", 16, RED, bold=True)

    # ---------------------------------------------------------------- E-stop sense divider -> A3
    s.dot(980, 340)
    s.wire([(980, 340), (860, 340), (860, 600)], GREY, 4)
    s.resistor(860, 410, "10 kΩ", vertical=True)
    s.resistor(860, 550, "4.7 kΩ", vertical=True)
    s.gnd(860, 600)
    s.dot(860, 480)
    s.wire([(860, 480), (520, 480), (520, 850), (432, 850)], TEAL)
    s.text(540, 468, "E-stop sense → A3: 3.8 V released, 0 V pressed", 16, "#333", halo=True)

    # ---------------------------------------------------------------- Arduino Uno
    s.block(60, 620, 360, 900, "Arduino", "UNO R3", UNO_FILL, name_at="middle")
    s.pin(110, 620, "GND", "top")
    s.pin(230, 620, "VIN", "top")
    for name, y in {"5V": 700, "A3": 850, "D5": 950, "D2": 1050, "D3": 1150, "D7": 1380,
                    "D10": 1460}.items():
        s.pin(420, y, name, "right")
    s.wire([(432, 700), (460, 700)], RED, 4)
    s.vflag(460, 700)

    # ---------------------------------------------------------------- L298N
    s.block(900, 860, 400, 380, "L298N", "H-bridge driver", PART_FILL, name_at="middle")
    s.pin(980, 860, "+12V", "top")
    s.pin(1120, 860, "GND", "top")
    s.pin(1240, 860, "5V", "top")
    s.text(1262, 846, "leave unconnected", 15, "#666")
    s.text(1100, 1112, "ENA jumper removed", 15, "#dfe6ea", anchor="middle")
    s.text(1100, 1134, "5V-EN jumper on", 15, "#dfe6ea", anchor="middle")
    for name, y in {"ENA": 950, "IN2": 1050, "IN1": 1150}.items():
        s.pin(900, y, name, "left")
    s.pin(1300, 950, "OUT2", "right")
    s.pin(1300, 1150, "OUT1", "right")
    s.dot(1120, 780)
    s.wire([(1120, 780), (1060, 780)], BLACK, 4)
    s.gnd(1060, 780)
    s.text(1135, 770, "star point: Uno GND and every ground symbol join here", 15, "#333", halo=True)

    # control wires
    s.wire([(432, 950), (888, 950)], ORANGE, label="D5 → ENA (PWM = speed)", at=(450, 938))
    s.dot(780, 950)
    s.wire([(780, 950), (780, 870)], GREY, 4)
    s.resistor(780, 910, "10 kΩ", vertical=True, size=50)
    s.gnd_up(780, 870)
    s.text(760, 892, "R14 pull-down:", 15, "#666", anchor="end")
    s.text(760, 912, "motor off while the Uno resets", 15, "#666", anchor="end")
    s.wire([(432, 1050), (888, 1050)], BLUE, label="D2 → IN2 (LOWER)", at=(450, 1038))
    s.wire([(432, 1150), (888, 1150)], YELLOW)
    s.text(450, 1180, "D3 (LIFT)", 17, "#333", halo=True)
    s.switch(560, 1150, "Top limit switch", note="", nc=True)
    s.text(536, 1142, "COM", 13, "#444", anchor="end")
    s.text(632, 1142, "NC", 13, "#444")
    s.dot(780, 1150)
    s.wire([(780, 1150), (780, 1240)], GREY, 4)
    s.resistor(780, 1205, "10 kΩ", vertical=True, note="pull-down", size=50)
    s.gnd(780, 1240)

    # ---------------------------------------------------------------- motor + encoder
    s.block(1900, 860, 380, 400, "GA25-370 12 V", "45:1 gear motor + Hall encoder", PART_FILL)
    s.pin(1900, 950, "M2 (white)", "left")
    s.pin(1900, 1150, "M1 (red)", "left")
    s.wire([(1312, 950), (1888, 950)], WHITE, label="OUT2 → M2", at=(1318, 938))
    s.wire([(1312, 1150), (1888, 1150)], RED, label="OUT1 → M1", at=(1318, 1138))
    s.dot(1840, 950)
    s.dot(1840, 1150)
    s.wire([(1840, 950), (1840, 1150)], GREY, 4)
    capacitor_v(s, 1840, 1050, "100 nF")
    s.text(2090, 1196, "encoder: VCC blue · GND black · A yellow · B green", 15, "#dfe6ea", anchor="middle")
    for name, x in {"VCC": 1960, "GND": 2040, "A": 2140, "B": 2220}.items():
        s.pin(x, 1260, name, "bottom")
    s.dflag(1960, 1272)
    s.gnd(2040, 1272)
    s.wire([(2140, 1272), (2140, 1380), (432, 1380)], YELLOW)
    s.text(450, 1368, "D7 ← encoder A (yellow)", 17, "#333", halo=True)
    s.wire([(2220, 1272), (2220, 1460), (432, 1460)], GREEN)
    s.text(450, 1448, "D10 ← encoder B (green)", 17, "#333", halo=True)
    s.dot(1800, 1380)
    s.wire([(1800, 1380), (1800, 1310)], GREY, 4)
    s.resistor(1800, 1336, "4.7 kΩ", vertical=True, size=50)
    s.vflag(1800, 1310)
    s.dot(1880, 1460)
    s.wire([(1880, 1460), (1880, 1525)], GREY, 4)
    s.resistor(1880, 1497, "4.7 kΩ", vertical=True, size=50)
    s.dflag(1880, 1525)
    s.text(2280, 1540, "Lifts the wrong way? swap M1 and M2 (never IN1 / IN2)", 15, "#666", anchor="end")

    lines = [
        "12 V battery + → D1 1N5822 (stripe away from the battery, blocks a reversed battery) → 2 A fuse → power switch "
        "→ splits: LM2596 IN+ (Uno power) and E-STOP NC → L298N +12V (motor power only).",
        "LM2596: measure and set OUT = 7.5 V before connecting → Uno VIN, OUT− → Uno GND. Never 5 V into VIN "
        "(VIN needs ≥ 7 V).",
        "12 V − → L298N GND = star point; Uno GND joins it there. L298N 5V terminal unconnected, 5V-EN jumper on, "
        "ENA jumper removed.",
        "D5 → ENA (PWM) + 10 kΩ ENA → GND (R14), D2 → IN2 (LOWER), D3 → limit switch COM, NC → IN1 (LIFT) + 10 kΩ IN1 → GND: at the top "
        "IN1 falls LOW.",
        "OUT1 → motor M1 (red), OUT2 → motor M2 (white), 100 nF across M1–M2. No current sensor: a jam is "
        "detected from the encoder.",
        "Encoder: VCC (blue) 5V, GND (black), A (yellow) → D7, B (green) → D10, each with 4.7 kΩ to 5V. "
        "Never 12 V on the encoder wires.",
        "E-stop sense: 12 V after E-STOP → 10 kΩ → A3 → 4.7 kΩ → GND = 3.8 V released, 0 V pressed "
        "(12 V straight into A3 would kill it).",
    ]
    s.notes(1620, lines, title="Connections")
    return s


if __name__ == "__main__":
    draw().save_with_png(NAME)
