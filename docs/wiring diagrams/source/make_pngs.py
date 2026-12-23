"""Draws the HC-05, IR, ultrasonic, control panel and whole-crane wiring diagrams as SVG + PNG.

Run:  python "docs/wiring diagrams/source/make_pngs.py"
Writes into docs/wiring diagrams/:
    hc05_arduino_wiring.svg / .png         HC-05 on AltSoftSerial D8 / D9 (1 kΩ / 2 kΩ divider into RXD)
    ir_top_sensor_wiring.svg / .png        IR top-of-travel sensor (A2)
    ultrasonic_hcsr04_wiring.svg / .png    HC-SR04 under the basket (D4 / D11)
    control_panel_wiring.svg / .png        LCD + HW-061 (PCF8574T) on I2C, STOP, buzzer, E-stop sense
    full-crane-wiring.svg / .png           everything: Uno, power, motor, sensors, HC-05, panel
PNGs are rendered with a headless Edge / Chrome (see render_png in make_diagrams.py).
Pins follow docs/exp/01-overview-power-and-pins.md (Simscuit pin map, 20-12-2026).
"""

from make_diagrams import (BLACK, BLUE, BROWN, GREEN, GREY, MOD_FILL, ORANGE, PART_FILL, PURPLE, RED, TEAL, UNO_FILL,
                           WHITE, YELLOW, Svg, panel, ultrasonic)
from make_motor_power import capacitor_v, diode, fuse

AMBER = "#ffb300"


def flag_left(s, x, y, kind):
    """Short wire from a left-edge pin at (x, y) to a 5V arrow or a ground symbol 50 px to the left.

    @param s Svg canvas.  @param x, y Pin position.  @param kind "5V" or "GND".  @return None.
    """
    s.wire([(x - 12, y), (x - 60, y)], RED if kind == "5V" else BLACK, 4)
    if kind == "5V":
        s.vflag(x - 60, y)
    else:
        s.gnd(x - 60, y)


# ---------------------------------------------------------------------------------------------------- HC-05
def hc05():
    """HC-05 (ZS-040) → Uno on AltSoftSerial D8 / D9, with the 1 kΩ / 2 kΩ divider into RXD.

    @return Svg canvas.
    """
    s = Svg(1600, 1060, "HC-05 Bluetooth → Arduino Uno (AltSoftSerial D8 / D9, divider into RXD)",
            "The HC-05 only carries the crane_link text lines between the Uno and the phone app (9600 baud). "
            "Its RXD is a 3.3 V input, so D9 goes through a divider.")
    s.block(60, 130, 320, 640, "Arduino", "UNO R3", UNO_FILL, name_at="middle")
    for name, y in {"D9 TX": 300, "D8 RX": 400, "GND": 500, "5V": 600}.items():
        s.pin(380, y, name, "right")
    s.text(220, 730, "AltSoftSerial: pins fixed", 15, "#dfe6ea", anchor="middle")

    s.block(1180, 130, 320, 640, "HC-05", "ZS-040 · Bluetooth SPP", "#1b5e20", name_at="middle")
    for name, y in {"STATE": 200, "RXD": 300, "TXD": 400, "GND": 500, "VCC": 600, "EN": 700}.items():
        s.pin(1180, y, name, "left")
    for y in (200, 700):
        s.wire([(1168, y), (1110, y)], GREY, 4)
        s.parts.append(f'<path d="M {1100} {y - 10} l 20 20 M {1100} {y + 10} l 20 -20" stroke="#c62828" '
                       f'stroke-width="4"/>')
    s.text(1090, 206, "not connected", 15, "#666", anchor="end")
    s.text(1090, 706, "not connected (HIGH at power-up = AT mode)", 15, "#666", anchor="end")

    # D9 -> R1 -> node -> RXD ; node -> R2 -> GND (drawn upwards so it never crosses the TXD wire)
    s.wire([(392, 300), (1168, 300)], ORANGE)
    s.text(410, 288, "D9 → R1 → RXD", 17, "#333", halo=True)
    s.resistor(620, 300, "R1 = 1 kΩ", size=90)
    s.dot(820, 300)
    s.wire([(820, 300), (820, 190)], GREY, 4)
    s.resistor(820, 240, "R2 = 2 kΩ", vertical=True, note="(1 kΩ as built → 2.5 V)", size=60)
    s.gnd_up(820, 190)
    s.text(1000, 340, "≈ 3.3 V into RXD", 16, "#333", bold=True, anchor="middle")

    s.wire([(392, 400), (1168, 400)], GREEN, label="D8 ← TXD, direct (3.3 V HIGH, the Uno reads it as HIGH)",
           at=(410, 388))
    s.wire([(392, 500), (1168, 500)], BLACK, label="GND → GND (common)", at=(410, 488))
    s.wire([(392, 600), (1168, 600)], RED, label="5V → VCC (board has its own 3.3 V regulator)", at=(410, 588))

    s.notes(830, [
        "D9 → R1 1 kΩ → node → HC-05 RXD, node → R2 2 kΩ → GND: 5 V × 2 / 3 = 3.3 V. Two 1 kΩ (as built) give 2.5 V: "
        "works, less margin. Never swap R1 / R2 (1.67 V is too low).",
        "TXD → D8 straight, no resistor. VCC → 5V (label: 3.6–6 V), GND → GND. STATE and EN stay unconnected.",
        "AltSoftSerial (Paul Stoffregen, Library Manager) uses Timer1, so RX = D8 and TX = D9 are fixed. "
        "Code: AltSoftSerial bt; bt.begin(9600);",
        "Moved from D10 / D11 (SoftwareSerial) on 20-12-2026: SoftwareSerial blocks interrupts and would lose encoder "
        "pulses. D10 is now encoder B, D11 the ultrasonic Echo.",
        "Pair in Android settings (PIN 1234 or 0000), then in the app: Connect → Crane → pick the HC-05. "
        "LED: fast blink = waiting, two blinks every 2 s = connected.",
    ])
    return s


# ---------------------------------------------------------------------------------------------------- IR sensor
def ir():
    """IR top sensor (FC-51 style) → Uno A2, with a side view of where it sits on the arm.

    @return Svg canvas.
    """
    s = Svg(1560, 900, "IR top-of-travel sensor (FC-51 module) → Arduino Uno A2",
            "ON / OFF sensor: OUT goes LOW when the hook (or a white flag on it) comes within the set distance.")
    s.block(60, 130, 320, 440, "Arduino", "UNO R3", UNO_FILL, name_at="middle")
    for name, y in {"5V": 220, "A2": 320, "GND": 420}.items():
        s.pin(380, y, name, "right")
    s.pin(380, 520, "D13", "right")
    s.text(392, 556, "built-in LED “L” mirrors the sensor (on = TOP)", 15, "#666")

    s.block(820, 150, 320, 340, "IR module", "FC-51 · LM393", "#00695c")
    for name, y in {"VCC": 220, "OUT": 320, "GND": 420}.items():
        s.pin(820, y, name, "left")
    # the two "eyes" + potentiometer on the module
    s.parts.append('<circle cx="1090" cy="290" r="22" fill="#e3f2fd" stroke="#111" stroke-width="3"/>')
    s.parts.append('<circle cx="1090" cy="350" r="22" fill="#212121" stroke="#111" stroke-width="3"/>')
    s.text(1060, 296, "IR LED", 14, "#e0f2f1", anchor="end")
    s.text(1060, 356, "receiver", 14, "#e0f2f1", anchor="end")
    s.parts.append('<rect x="960" y="400" width="34" height="34" rx="4" fill="#1565c0"/>')
    s.parts.append('<circle cx="977" cy="417" r="9" fill="#e0e0e0"/>')
    s.text(1004, 424, "range pot", 14, "#e0f2f1")
    for dx in (0, 18, 36):
        s.parts.append(f'<path d="M {1122 + dx} 300 q 12 20 0 40" fill="none" stroke="#c62828" stroke-width="3"/>')

    s.wire([(380, 220), (820, 220)], RED, label="5V → VCC", at=(400, 208))
    s.wire([(380, 320), (820, 320)], TEAL, label="OUT → A2 (direct, no resistor)", at=(400, 308))
    s.wire([(380, 420), (820, 420)], BLACK, label="GND → GND", at=(400, 408))
    s.text(600, 360, "LOW = detected (TOP) · HIGH = clear", 15, "#555", anchor="middle")

    # side view: arm tip, IR under the arm next to the rope, hook coming up
    x0 = 1260
    s.text(x0 + 110, 140, "Side view (arm tip)", 18, "#222", bold=True, anchor="middle")
    s.parts.append(f'<rect x="{x0 - 30}" y="170" width="270" height="34" fill="#a1887f"/>')
    s.text(x0 + 70, 193, "arm (MDF)", 14, "white", anchor="middle")
    s.parts.append(f'<circle cx="{x0 + 200}" cy="226" r="22" fill="#bdbdbd" stroke="#555" stroke-width="3"/>')
    s.text(x0 + 236, 232, "pulley", 13, "#333")
    s.wire([(x0 + 222, 226), (x0 + 222, 330)], "#6d4c41", 3)
    s.text(x0 + 232, 276, "rope", 13, "#555")
    s.parts.append(f'<rect x="{x0 + 110}" y="204" width="60" height="28" rx="4" fill="#00695c"/>')
    s.text(x0 + 104, 224, "IR", 14, "#00695c", bold=True, anchor="end")
    for dy in (0, 14, 28):
        s.parts.append(f'<path d="M {x0 + 122} {240 + dy} q 18 10 36 0" fill="none" stroke="#c62828" '
                       f'stroke-width="3"/>')
    s.parts.append(f'<line x1="{x0 + 60}" y1="290" x2="{x0 + 205}" y2="290" stroke="#c62828" stroke-width="2" '
                   f'stroke-dasharray="6 5"/>')
    s.text(x0 + 56, 296, "trips here", 13, "#c62828", anchor="end")
    s.parts.append(f'<rect x="{x0 + 126}" y="314" width="30" height="16" fill="#ffffff" stroke="#555"/>')
    s.text(x0 + 104, 328, "white flag", 13, "#333", anchor="end")
    s.parts.append(f'<rect x="{x0 + 120}" y="330" width="150" height="60" fill="#ffcc80" stroke="#ef6c00"/>')
    s.text(x0 + 185, 366, "hook (rising)", 13, "#333", anchor="middle")
    s.text(x0 + 110, 430, "trip distance 2 – 5 cm,", 14, "#333", bold=True, anchor="middle")
    s.text(x0 + 110, 450, "set with the range pot", 13, "#555", anchor="middle")

    s.notes(640, [
        "VCC → 5V, GND → GND, OUT → A2. OUT is already a clean 0 / 5 V signal (LM393 with its own pull-up): no resistor.",
        "Active LOW: nothing in front → OUT HIGH (clear); object in front → OUT LOW = TOP. Firmware debounces 20 ms.",
        "A2 is used as a digital input (it was D2 in milestone 1; D2 now drives the L298N IN2).",
        "Pot clockwise = longer range. Set it to trip 2–5 cm before the hook reaches the top; keep it out of sunlight.",
        "Separate from the top limit switch (in the IN1 wire, see motor-power-L298N-wiring.png): IR = software stop, "
        "switch = hardware backup.",
        "Check: hand 3 cm in front → module LED on, Uno LED 13 on, Serial Monitor “IR TOP”, app shows amber IR TOP.",
    ])
    return s


def dip8(s, x, y, name, sub, top, bottom):
    """Draws an 8-pin DIP chip seen from the top (notch left, pin 1 bottom-left) with 30 px legs.

    @param s Svg canvas.  @param x, y Top-left of the 280 × 100 body.  @param name, sub Text in the middle.
    @param top Labels of pins 8, 7, 6, 5 (left to right).  @param bottom Labels of pins 1, 2, 3, 4.
    @return x of each pin column (4 values, left to right); top legs end at y − 30, bottom legs at y + 130.
    """
    xs = [x + 35 + 70 * i for i in range(4)]
    for px in xs:
        s.parts.append(f'<rect x="{px - 6}" y="{y - 30}" width="12" height="30" fill="#9e9e9e"/>')
        s.parts.append(f'<rect x="{px - 6}" y="{y + 100}" width="12" height="30" fill="#9e9e9e"/>')
    s.parts.append(f'<rect x="{x}" y="{y}" width="280" height="100" rx="8" fill="#2b2d31"/>')
    s.parts.append(f'<circle cx="{x}" cy="{y + 50}" r="12" fill="#f7f7f5"/>')
    for i, px in enumerate(xs):
        s.text(px, y + 20, f"{8 - i} {top[i]}", 13, "#cfd8dc", anchor="middle")
        s.text(px, y + 92, f"{i + 1} {bottom[i]}", 13, "#cfd8dc", anchor="middle")
    s.text(x + 140, y + 52, name, 20, "white", bold=True, anchor="middle")
    s.text(x + 140, y + 72, sub, 13, "#cfd8dc", anchor="middle")
    return xs


# ---------------------------------------------------------------------------------------------- whole crane
def system():
    """Whole crane: power path, Uno, L298N + motor/encoder, HC-05, load cell, IR, HC-SR04, control panel.

    @return Svg canvas.
    """
    s = Svg(3060, 3010, "Crane Overload: full wiring (Arduino Uno, power, motor, sensors, HC-05, control panel)",
            "Every 5V arrow = the Uno 5V pin · every ground symbol = common GND (star point at the L298N GND terminal) · "
            "wires that cross with a gap are not connected · motor current never flows through the Uno.")

    # ================================================================ power path (top)
    s.block(40, 110, 260, 170, "12 V battery", "2000 mAh", "#5d4037", name_at="middle")
    s.pin(300, 150, "−", "right")
    s.pin(300, 240, "+", "right")
    s.wire([(312, 150), (2100, 150), (2100, 628)], BLACK)
    s.text(1300, 138, "12 V −  →  L298N GND (star point)", 17, "#333", halo=True)
    s.wire([(312, 240), (1960, 240), (1960, 628)], RED)
    diode(s, 358, 240, "D1 1N5822")
    s.text(318, 282, "blocks a reversed battery", 13, "#666")
    fuse(s, 470, 240, "2 A fuse")
    s.switch(535, 240, "Power switch")
    s.dot(640, 240)
    s.switch(1700, 240, "E-STOP (NC)", nc=True)
    s.text(1730, 290, "mushroom, latching", 14, "#666", anchor="middle")
    s.text(1972, 470, "+12 V", 16, RED, bold=True)

    # LM2596 buck -> VIN
    s.wire([(640, 240), (640, 315), (688, 315)], RED)
    s.block(700, 280, 300, 80, "LM2596 → 7.5 V", "", MOD_FILL, name_at="middle")
    s.pin(700, 315, "", "left")
    s.pin(1000, 315, "", "right")
    s.text(690, 300, "IN+", 14, "#333", anchor="end")
    s.text(1010, 300, "OUT+", 14, "#333")
    s.pin(850, 360, "", "bottom")
    s.wire([(850, 372), (850, 380)], BLACK, 4)
    s.gnd(850, 380)
    s.text(868, 400, "IN− / OUT−", 13, "#333")
    s.wire([(1012, 315), (1330, 315), (1330, 368)], RED)
    s.text(1100, 304, "7.5 V → Uno VIN", 15, RED, bold=True)

    # E-stop sense divider -> A3
    s.dot(1860, 240)
    s.wire([(1860, 240), (1860, 540)], GREY, 4)
    s.resistor(1860, 330, "10 kΩ", vertical=True, size=60)
    s.dot(1860, 430)
    s.resistor(1860, 490, "4.7 kΩ", vertical=True, size=60)
    s.gnd(1860, 540)
    s.wire([(1860, 430), (1562, 430)], TEAL)
    s.text(1580, 418, "A3 ← E-stop sense", 15, "#333", halo=True)
    s.text(1580, 456, "3.8 V released · 0 V pressed", 13, "#555")

    # ================================================================ Arduino Uno (centre)
    s.block(1150, 380, 400, 1580, "Arduino", "UNO R3", UNO_FILL, name_at="middle")
    s.pin(1330, 380, "VIN", "top")
    s.pin(1450, 380, "5V", "top")
    s.vflag(1450, 368)
    s.text(1470, 330, "(feeds every 5V arrow)", 13, RED)
    for name, y in {"D8": 500, "D9": 580, "A1": 770, "A2": 1440, "D4": 1650, "D11": 1720}.items():
        s.pin(1150, y, name, "left")
    for name, y in {"A3": 430, "D5": 700, "D2": 800, "D3": 900, "D7": 1380, "D10": 1460,
                    "GND": 1560}.items():
        s.pin(1550, y, name, "right")
    s.wire([(1562, 1560), (1620, 1560)], BLACK, 4)
    s.gnd(1620, 1560)
    s.text(1650, 1590, "Uno GND → L298N GND (star point)", 14, "#333")
    s.text(1350, 1560, "USB: upload + Serial Monitor", 13, "#dfe6ea", anchor="middle")
    s.text(1350, 1300, "D13 = built-in LED (IR mirror)", 13, "#dfe6ea", anchor="middle")
    s.text(1350, 1320, "D0 / D1 kept free (USB)", 13, "#dfe6ea", anchor="middle")

    # ================================================================ left: HC-05, load cell, IR, ultrasonic
    # HC-05
    s.block(300, 400, 260, 220, "HC-05", "Bluetooth SPP", "#1b5e20")
    s.pin(560, 500, "TXD", "right")
    s.pin(560, 580, "RXD", "right")
    s.pin(300, 500, "VCC", "left")
    s.pin(300, 580, "GND", "left")
    flag_left(s, 300, 500, "5V")
    flag_left(s, 300, 580, "GND")
    s.wire([(572, 500), (1138, 500)], GREEN, label="D8 ← TXD (3.3 V, direct)", at=(600, 488))
    s.wire([(572, 580), (1138, 580)], ORANGE)
    s.text(600, 568, "RXD ← D9 (divider → 3.3 V)", 15, "#333", halo=True)
    s.resistor(990, 580, "", size=70)
    s.text(990, 618, "1 kΩ", 15, "#5d4037", bold=True, anchor="middle")
    s.dot(800, 580)
    s.wire([(800, 580), (800, 690)], GREY, 4)
    s.resistor(800, 640, "2 kΩ", vertical=True, size=50)
    s.gnd(800, 690)

    # load cell -> AD620 in-amp, REF from a 2.2 k / 1 k divider buffered by the LM358, OUT -> RC filter -> A1
    s.parts.append('<rect x="40" y="790" width="170" height="120" rx="10" fill="#607d8b"/>')
    s.text(125, 935, "Load cell 5 kg", 17, "#333", bold=True, anchor="middle")
    s.text(125, 955, "(wire end = fixed end)", 13, "#666", anchor="middle")
    for name, y in (("E+ red", 815), ("E− black", 840), ("S− white", 865), ("S+ green", 890)):
        s.text(200, y + 5, name, 13, "white", anchor="end")
    ad = dip8(s, 420, 860, "AD620AN", "in-amp, G ≈ 275", ("RG", "+Vs", "OUT", "REF"), ("RG", "−IN", "+IN", "−Vs"))
    s.wire([(210, 815), (260, 815)], RED, 5)
    s.vflag(260, 815)
    s.wire([(210, 840), (300, 840), (300, 850)], BLACK, 5)
    s.gnd(300, 850)
    s.wire([(210, 865), (250, 865), (250, 1040), (ad[1], 1040), (ad[1], 990)], WHITE, 5)
    s.wire([(210, 890), (230, 890), (230, 1060), (ad[2], 1060), (ad[2], 990)], GREEN, 5)
    s.text(270, 1032, "S− → pin 2", 13, "#333", halo=True)
    s.text(270, 1082, "S+ → pin 3 (swap S+ / S− if the weight reads negative)", 13, "#333", halo=True)
    # RG between pins 1 and 8
    s.wire([(ad[0], 830), (ad[0], 815), (390, 815), (390, 1005), (ad[0], 1005), (ad[0], 990)], "#555", 4)
    s.resistor(390, 910, "", vertical=True, size=70)
    s.text(372, 906, "RG", 15, "#5d4037", bold=True, anchor="end")
    s.text(372, 926, "180 Ω", 15, "#5d4037", bold=True, anchor="end")
    # pin 7 +Vs, pin 4 -Vs
    s.wire([(ad[1], 830), (ad[1], 800)], RED, 4)
    s.vflag(ad[1], 800)
    s.wire([(ad[3], 990), (ad[3], 1000)], BLACK, 4)
    s.gnd(ad[3], 1000)
    # decoupling: each 100 nF soldered right at its chip's supply pins, 10 µF on the 5V rail
    s.text(60, 1110, "Decoupling (solder each 100 nF right at its chip):", 14, "#333", bold=True)
    for cx, val, note in ((200, "100 nF", "AD620 7–4"), (380, "100 nF", "LM358 8–4"), (560, "10 µF", "5V–GND")):
        s.vflag(cx, 1200)
        s.wire([(cx, 1200), (cx, 1290)], GREY, 4)
        capacitor_v(s, cx, 1245, val, note)
        s.gnd(cx, 1290)
    s.text(590, 1240, "+", 20, "#111", bold=True)
    # pin 6 OUT -> 16 k -> A1, 1 uF to GND
    s.wire([(ad[2], 830), (ad[2], 770), (1138, 770)], BLUE)
    s.resistor(840, 770, "16 kΩ", size=70)
    s.dot(960, 770)
    s.wire([(960, 770), (960, 860)], GREY, 4)
    capacitor_v(s, 960, 815, "1 µF")
    s.gnd(960, 860)
    s.text(1000, 758, "→ A1 (≈ 10 Hz)", 15, "#333", halo=True)
    # LM358 follower drives REF (pin 5)
    lm = dip8(s, 790, 1080, "LM358", "REF buffer (follower)", ("V+", "OUTB", "IN−B", "IN+B"),
              ("OUTA", "IN−A", "IN+A", "GND"))
    s.wire([(ad[3], 830), (ad[3], 805), (760, 805), (760, 1240), (lm[0], 1240), (lm[0], 1210)], PURPLE)
    s.dot(lm[0], 1240)
    s.wire([(lm[0], 1240), (lm[1], 1240), (lm[1], 1210)], PURPLE)
    s.text(772, 925, "REF ≈ 1.56 V", 15, PURPLE, bold=True)
    s.text(772, 945, "pin 5 ← LM358 pin 1 (1–2 joined)", 13, "#333")
    s.wire([(lm[0], 1050), (lm[0], 1040)], RED, 4)
    s.vflag(lm[0], 1040)
    s.wire([(lm[1], 1050), (lm[1], 1030), (lm[2], 1030), (lm[2], 1050)], "#555", 4)
    s.gnd_up(lm[3], 1050)
    s.text((lm[1] + lm[2]) / 2, 1020, "unused half", 12, "#555", anchor="middle")
    s.wire([(lm[3], 1210), (lm[3], 1220)], BLACK, 4)
    s.gnd(lm[3], 1220)
    # 2.2 k / 1 k divider -> LM358 pin 3
    s.wire([(690, 1140), (690, 1370)], GREY, 4)
    s.vflag(690, 1140)
    s.resistor(690, 1195, "", vertical=True, size=50)
    s.text(672, 1201, "2.2 kΩ", 15, "#5d4037", bold=True, anchor="end")
    s.resistor(690, 1320, "", vertical=True, size=50)
    s.text(672, 1326, "1 kΩ", 15, "#5d4037", bold=True, anchor="end")
    s.gnd(690, 1370)
    s.wire([(690, 1260), (lm[2], 1260), (lm[2], 1210)], ORANGE, 4)
    s.text(840, 1284, "5 V × 1 / 3.2 = 1.56 V → pin 3", 13, "#333")
    s.dot(690, 1260)

    # IR
    s.block(300, 1350, 260, 180, "IR module", "FC-51, arm tip", "#00695c")
    s.pin(300, 1440, "VCC", "left")
    s.pin(300, 1490, "GND", "left")
    s.pin(560, 1440, "OUT", "right")
    flag_left(s, 300, 1440, "5V")
    flag_left(s, 300, 1490, "GND")
    s.wire([(572, 1440), (1138, 1440)], TEAL, label="A2 ← IR OUT (LOW = top)", at=(760, 1428))

    # HC-SR04
    s.block(300, 1570, 260, 230, "HC-SR04", "under the basket", "#1565c0")
    s.pin(300, 1650, "VCC", "left")
    s.pin(300, 1720, "GND", "left")
    s.pin(560, 1650, "Trig", "right")
    s.pin(560, 1720, "Echo", "right")
    flag_left(s, 300, 1650, "5V")
    flag_left(s, 300, 1720, "GND")
    s.wire([(572, 1650), (1138, 1650)], ORANGE, label="D4 → Trig", at=(600, 1638))
    s.wire([(572, 1720), (1138, 1720)], GREEN, label="D11 ← Echo", at=(600, 1708))
    s.text(860, 1690, "4-core cable ≈ 0.7 m along the rope", 14, "#555", anchor="middle")

    # ================================================================ right: L298N, motor + encoder
    s.block(1900, 640, 350, 360, "L298N", "H-bridge", PART_FILL, name_at="middle")
    s.pin(1960, 640, "+12V", "top")
    s.pin(2100, 640, "GND", "top")
    s.pin(2200, 640, "5V", "top")
    s.text(2214, 626, "not connected", 13, "#666")
    s.dot(2100, 590)
    s.wire([(2100, 590), (2160, 590)], BLACK, 4)
    s.gnd(2160, 590)
    s.text(2114, 520, "star point", 14, "#333", bold=True)
    for name, y in {"ENA": 700, "IN2": 800, "IN1": 900}.items():
        s.pin(1900, y, name, "left")
    s.pin(2250, 700, "OUT2", "right")
    s.pin(2250, 900, "OUT1", "right")
    s.text(2075, 960, "ENA jumper removed", 13, "#dfe6ea", anchor="middle")

    s.wire([(1562, 700), (1888, 700)], ORANGE, label="D5 → ENA (PWM)", at=(1580, 688))
    s.dot(1800, 700)
    s.wire([(1800, 700), (1800, 620)], GREY, 4)
    s.resistor(1800, 660, "10 kΩ", vertical=True, size=50)
    s.gnd_up(1800, 620)
    s.text(1782, 648, "R14 pull-down: motor off", 13, "#666", anchor="end")
    s.text(1782, 666, "while the Uno resets", 13, "#666", anchor="end")
    s.wire([(1562, 800), (1888, 800)], BLUE, label="D2 → IN2 (LOWER)", at=(1580, 788))
    s.wire([(1562, 900), (1888, 900)], YELLOW)
    s.switch(1610, 900, "Top limit switch", nc=True)
    s.text(1640, 940, "D3 → COM, NC → IN1", 13, "#333", anchor="middle")
    s.dot(1800, 900)
    s.wire([(1800, 900), (1800, 975)], GREY, 4)
    s.resistor(1800, 945, "10 kΩ", vertical=True, size=40)
    s.gnd(1800, 975)

    s.block(2700, 620, 300, 640, "GA25-370", "12 V 45:1 + Hall encoder", PART_FILL)
    s.pin(2700, 700, "M2", "left")
    s.pin(2700, 900, "M1", "left")
    s.wire([(2262, 700), (2688, 700)], WHITE, label="OUT2 → M2", at=(2290, 688))
    s.wire([(2262, 900), (2688, 900)], RED, label="OUT1 → M1", at=(2290, 888))
    s.dot(2640, 700)
    s.dot(2640, 900)
    s.wire([(2640, 700), (2640, 900)], GREY, 4)
    capacitor_v(s, 2640, 800, "100 nF")
    s.text(2850, 1160, "encoder board", 14, "#dfe6ea", anchor="middle")
    for name, x in {"VCC": 2740, "GND": 2810, "A": 2880, "B": 2950}.items():
        s.pin(x, 1260, name, "bottom")
    s.dflag(2740, 1272)
    s.gnd(2810, 1272)
    s.wire([(2880, 1272), (2880, 1380), (1562, 1380)], YELLOW, label="D7 ← encoder A", at=(1580, 1368))
    s.wire([(2950, 1272), (2950, 1460), (1562, 1460)], GREEN, label="D10 ← encoder B", at=(1580, 1448))
    s.dot(2300, 1380)
    s.wire([(2300, 1380), (2300, 1310)], GREY, 4)
    s.resistor(2300, 1340, "4.7 kΩ", vertical=True, size=40)
    s.vflag(2300, 1310)
    s.dot(2420, 1460)
    s.wire([(2420, 1460), (2420, 1530)], GREY, 4)
    s.resistor(2420, 1497, "4.7 kΩ", vertical=True, size=40)
    s.dflag(2420, 1530)

    # ================================================================ bottom: control panel (moved down 340)
    s.parts.append('<g transform="translate(0,340)">')
    for name, x in {"A4": 1200, "A5": 1280, "D6": 1400, "D12": 1500}.items():
        s.pin(x, 1620, name, "bottom")
    s.parts.append('<rect x="190" y="1830" width="1560" height="540" rx="14" fill="none" stroke="#8d6e63" '
                   'stroke-width="2" stroke-dasharray="10 8"/>')
    s.text(1000, 1858, "Control panel (box lid)", 18, "#5d4037", bold=True)
    # I2C bus
    s.wire([(1200, 1632), (1200, 1720), (300, 1720), (300, 1888)], BLUE)
    s.wire([(1280, 1632), (1280, 1780), (420, 1780), (420, 1888)], YELLOW)
    s.text(1180, 1708, "A4 = SDA", 15, "#333", anchor="end", halo=True)
    s.text(1260, 1768, "A5 = SCL", 15, "#333", anchor="end", halo=True)
    s.dot(720, 1720)
    s.wire([(720, 1720), (720, 1928)], BLUE, over=True)
    s.dot(840, 1780)
    s.wire([(840, 1780), (840, 1928)], YELLOW)

    s.block(220, 1900, 320, 170, "LCD 16×2", "I2C 0x27", "#004d40", name_at="middle")
    s.pin(300, 1900, "SDA", "top")
    s.pin(420, 1900, "SCL", "top")
    s.pin(300, 2070, "VCC", "bottom")
    s.pin(420, 2070, "GND", "bottom")
    s.dflag(300, 2082)
    s.gnd(420, 2082)

    s.block(640, 1940, 340, 410, "HW-061", "PCF8574T, 0x20", "#4e342e", name_at="middle")
    s.pin(720, 1940, "SDA", "top")
    s.pin(840, 1940, "SCL", "top")
    s.pin(640, 2240, "VCC", "left")
    s.pin(640, 2300, "GND", "left")
    flag_left(s, 640, 2240, "5V")
    flag_left(s, 640, 2300, "GND")
    s.text(810, 2205, "bridge A0, A1, A2", 13, "#d7ccc8", anchor="middle")
    for i, (pn, name) in enumerate((("P0 (4)", "LIFT"), ("P1 (5)", "LOWER"), ("P2 (6)", "RESET"),
                                    ("P4 (11)", "MODE key (closed = REMOTE)"))):
        y = 1990 + 55 * i
        s.pin(980, y, pn, "right")
        s.wire([(992, y), (1040, y)], GREY, 4)
        s.switch(1040, y, "")
        s.wire([(1100, y), (1130, y)], GREY, 4)
        s.gnd(1130, y)
        s.text(1160, y + 6, name, 15, "#222", bold=True)
    for i, (pn, col, label) in enumerate((("P5 (12)", GREEN, "green: ready"), ("P6 (13)", AMBER, "amber: moving / ≥ 90 %"),
                                          ("P7 (14)", RED, "red: OVERLOAD / JAM / E-STOP"))):
        y = 2230 + 50 * i
        s.pin(980, y, pn, "right")
        s.wire([(992, y), (1020, y)], GREY, 4)
        s.resistor(1060, y, "330 Ω" if i == 0 else "", size=70)
        s.wire([(1095, y), (1150, y)], GREY, 4)
        s.parts.append(f'<circle cx="1166" cy="{y}" r="15" fill="{col}" stroke="#111" stroke-width="3"/>')
        s.wire([(1181, y), (1230, y)], GREY, 4)
        s.text(1260, y + 6, label, 15, "#222")
    s.wire([(1230, 2230), (1230, 2330)], RED, 4)
    s.vflag(1230, 2230)

    # STOP on D12, buzzer on D6
    s.wire([(1500, 1632), (1500, 1720), (1580, 1720)], ORANGE)
    s.switch(1580, 1720, "STOP (NC)", "opens when pressed", nc=True)
    s.wire([(1640, 1720), (1700, 1720), (1700, 1740)], ORANGE)
    s.gnd(1700, 1740)
    s.text(1512, 1700, "D12", 14, "#333", bold=True)
    s.text(1512, 1800, "INPUT_PULLUP", 13, "#666")
    s.wire([(1400, 1632), (1400, 1888)], PURPLE)
    s.text(1388, 1860, "D6", 14, "#333", bold=True, anchor="end")
    s.block(1340, 1900, 260, 110, "", "", "#37474f")
    s.pin(1400, 1900, "I/O", "top")
    s.text(1510, 1950, "Buzzer", 22, "white", bold=True, anchor="middle")
    s.text(1510, 1978, "active module", 14, "#dfe6ea", anchor="middle")
    s.text(1470, 2034, "VCC 5V · GND", 14, "#666", anchor="middle")
    s.parts.append('</g>')

    # ================================================================ legend (bottom right)
    lx, ly = 1840, 1900
    s.parts.append(f'<rect x="{lx}" y="{ly}" width="1160" height="560" rx="12" fill="#ffffff" stroke="#d9d9d9" '
                   f'stroke-width="2"/>')
    s.text(lx + 24, ly + 36, "Pin map at a glance", 20, "#222", bold=True)
    rows = [("D2 / D3 / D5", "L298N IN2 / IN1 (via top limit switch) / ENA"),
            ("D4 / D11", "HC-SR04 Trig / Echo"),
            ("D6", "buzzer"),
            ("D7 / D10", "motor encoder A / B (pin-change interrupts, 4.7 kΩ pull-ups)"),
            ("D8 / D9", "HC-05 TXD / RXD (AltSoftSerial, 1 k / 2 k divider on D9)"),
            ("D12", "STOP button (NC to GND)"),
            ("D13", "built-in LED (mirrors IR)"),
            ("A0", "spare (no current sensor: jam is detected from the encoder)"),
            ("A1", "load cell via AD620 + 16 kΩ / 1 µF"),
            ("A2", "IR top sensor"),
            ("A3", "E-stop sense (10 k / 4.7 k from 12 V after the E-STOP)"),
            ("A4 / A5", "I2C: LCD 0x27 + HW-061 (PCF8574T) 0x20; (n) = pin of its 16-pin row"),
            ("VIN", "LM2596 at 7.5 V (USB also fine on the bench)")]
    for i, (pin_, what) in enumerate(rows):
        y = ly + 76 + 36 * i
        s.text(lx + 24, y, pin_, 16, UNO_FILL, bold=True)
        s.text(lx + 200, y, what, 16, "#333")
    s.text(lx + 24, ly + 548, "Details: hc05_arduino_wiring · load-cell-AD620-wiring · ir_top_sensor_wiring · "
                              "ultrasonic_hcsr04_wiring · motor-power-L298N-wiring · control_panel_wiring", 13, "#666")

    s.notes(2760, [
        "Power: 12 V battery + → D1 1N5822 → 2 A fuse → power switch → (a) LM2596 set to 7.5 V → Uno VIN, (b) E-STOP (NC) → "
        "L298N +12V. The E-STOP cuts motor power in hardware; the Uno stays on and sees it on A3.",
        "One ground: 12 V −, L298N GND, Uno GND and every module GND meet at the L298N GND terminal (star point), so "
        "motor current never runs through sensor grounds.",
        "5 V branch (Uno 5V pin, ≈ 250 mA total): HC-05, load cell + AD620 + LM358, IR, HC-SR04, encoder, LCD, HW-061, "
        "LEDs, buzzer. Never feed the L298N 5V terminal into the Uno.",
        "Logic levels: only D9 → HC-05 RXD (5 V → 3.3 V, 1 k / 2 k divider) and 12 V → A3 (10 k / 4.7 k divider) "
        "need dividers; everything else connects directly.",
        "Load cell: E+ 5V, E− GND, S− → AD620 pin 2, S+ → pin 3; RG 180 Ω across pins 1–8 (gain ≈ 275); "
        "pin 5 REF ← LM358 follower of the 2.2 k / 1 k divider (1.56 V); pin 6 OUT → 16 kΩ → A1 with 1 µF to GND. 100 nF at AD620 7–4 and LM358 8–4, 10 µF on 5V–GND.",
        "Motor: OUT1 → M1, OUT2 → M2, 100 nF across the motor. Lifts the wrong way? Swap M1 and M2. "
        "At the top the limit switch opens IN1 and the 10 kΩ pulls it LOW. R14 holds ENA LOW until the Uno drives D5 "
        "(remove the ENA jumper).",
    ], title="Notes")
    return s


if __name__ == "__main__":
    hc05().save_with_png("hc05_arduino_wiring")
    ir().save_with_png("ir_top_sensor_wiring")
    ultrasonic().save_with_png("ultrasonic_hcsr04_wiring")
    panel().save_with_png("control_panel_wiring")
    system().save_with_png("full-crane-wiring", px=4000)
