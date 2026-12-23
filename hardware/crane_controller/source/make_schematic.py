"""Generates the crane controller board schematic (KiCad 8 or newer) from the wiring in docs/exp/01-09.

Run:  python make_schematic.py   -> ../crane_controller.kicad_sch / .kicad_pro, ../crane.kicad_sym, ../sym-lib-table,
                                    ../crane.pretty, ../fp-lib-table, ../bom.csv
Then: python check_schematic.py  -> traces the nets in the written file, compares them with the expected list, draws it.
Once the schematic is edited by hand in KiCad, do not run this again: it overwrites the file.
References of the connectors (J1, J2, J14 ...) are the part numbers in docs/wiring diagrams/pcb-layout-nano.png.
"""
import csv
import json
from pathlib import Path

from kicad_writer import SHEET, Schematic, Symbol

OUT = Path(__file__).resolve().parent.parent
s = Schematic()

# footprints from KiCad's standard libraries; the buck module's is ours (crane.pretty)
SCREW = "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-{0}-5.08_1x{0:02d}_P5.08mm_Horizontal"
HEAD = "Connector_PinHeader_2.54mm:PinHeader_1x{:02d}_P2.54mm_Vertical"
XH = "Connector_JST:JST_XH_B{0}B-XH-A_1x{0:02d}_P2.50mm_Vertical"
RES = "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
DIP = "Package_DIP:DIP-8_W7.62mm_Socket"


# ------------------------------------------------------------------------------------------------ symbols
def box(name, width, left=(), right=(), pitch=1, prefix="U"):
    """Rectangular symbol, origin at its top-left corner, first pin one unit down.

    @param name Name.  @param width Width.  @param left, right Pins (number, name, type), top to bottom.
    @param pitch Units between pins.  @param prefix Reference prefix.  @return Symbol.
    """
    h = (max(len(left), len(right)) - 1) * pitch + 2
    pins = [(str(n), nm, t, -1, 1 + i * pitch, "L") for i, (n, nm, t) in enumerate(left)]
    pins += [(str(n), nm, t, width + 1, 1 + i * pitch, "R") for i, (n, nm, t) in enumerate(right)]
    return Symbol(name, pins, [("rect", ((0, 0), (width, h)), 0.254, "background")], (0, -0.5), (0, h + 0.7), prefix,
                  show_pins=True, ref_just="left", val_just="left")


def conn(name, names, side):
    """Connector with its pins on one side.  @param name Name.  @param names Pin names, pin 1 first.
    @param side L / R.  @return Symbol."""
    pins = [(i + 1, nm, "passive") for i, nm in enumerate(names)]
    return box(name, 6, **{"left" if side == "L" else "right": pins}, prefix="J")


def two_pin(name, prefix, length, horizontal, graphics, names=("1", "2"), numbers=("1", "2")):
    """Two-pin part, origin at pin 1, pin 2 `length` to the right or below.

    @param name Name.  @param prefix Reference prefix.  @param length Pin distance.  @param horizontal Direction.
    @param graphics Body lines.  @param names, numbers Pin names and numbers.  @return Symbol.
    """
    ends = ((0, 0, "L"), (length, 0, "R")) if horizontal else ((0, 0, "U"), (0, length, "D"))
    pins = [(numbers[i], names[i], "passive", *ends[i]) for i in range(2)]
    if horizontal:
        return Symbol(name, pins, graphics, (length / 2, -1), (length / 2, 1.1), prefix, pin_len=0.5)
    mid = length / 2
    return Symbol(name, pins, graphics, (0.8, mid - 0.45), (0.8, mid + 0.45), prefix, pin_len=0.5, ref_just="left",
                  val_just="left")


def line(*pts, fill="none"):
    """Polyline graphic.  @param pts Points.  @param fill KiCad fill type.  @return Graphic tuple."""
    return ("line", pts, 0.254, fill)


R_V = two_pin("R_V", "R", 3, False, [("rect", ((-0.4, 0.5), (0.4, 2.5)), 0.254, "none")])
R_H = two_pin("R_H", "R", 3, True, [("rect", ((0.5, -0.4), (2.5, 0.4)), 0.254, "none")])
F_H = two_pin("Fuse_H", "F", 3, True, [("rect", ((0.5, -0.4), (2.5, 0.4)), 0.254, "none"), line((0.5, 0), (2.5, 0))])
D_H = two_pin("D_Schottky_H", "D", 3, True,
              [line((0.5, 0), (2.5, 0)), line((1, -0.5), (1, 0.5), (2, 0), (1, -0.5), fill="outline"),
               line((1.75, -0.3), (1.75, -0.5), (2, -0.5), (2, 0.5), (2.25, 0.5), (2.25, 0.3))],
              ("A", "K"), ("2", "1"))
LED_H = two_pin("LED_H", "D", 3, True,
                [line((0.5, 0), (2.5, 0)), line((2, -0.5), (2, 0.5), (1, 0), (2, -0.5), fill="outline"),
                 line((1, -0.5), (1, 0.5)), line((1.3, -0.6), (0.9, -1)), line((1.7, -0.6), (1.3, -1))],
                ("K", "A"))
SW_H = two_pin("SW_H", "SW", 3, True, [line((0.5, 0), (0.9, 0)), line((0.9, 0), (2.1, -0.6)), line((2.1, 0), (2.5, 0))])
PLATES = [line((0, 0.5), (0, 0.85)), line((-0.7, 0.85), (0.7, 0.85)), line((-0.7, 1.15), (0.7, 1.15)),
          line((0, 1.15), (0, 1.5))]
C_V = two_pin("C_V", "C", 2, False, PLATES)
CP_V = two_pin("C_Polarized_V", "C", 2, False,
               PLATES + [line((-0.9, 0.3), (-0.4, 0.3)), line((-0.65, 0.05), (-0.65, 0.55))])
HOLE = Symbol("MountingHole", [], [("circle", ((0, 0), 0.5), 0.4, "none")], (0.8, -0.1), (0.8, 0.7), "H",
              ref_just="left", val_just="left")

_power = {}
_pwr_n = 0


def power(net, side, x, y):
    """Power symbol whose pin sits at (x, y).

    @param net Net name.  @param side Direction the symbol points: L R U D.  @param x, y Pin position.  @return None.
    """
    global _pwr_n
    key = (net, side)
    if key not in _power:
        dx, dy = {"L": (-1, 0), "R": (1, 0), "U": (0, -1), "D": (0, 1)}[side]
        if net == "GND":
            gfx = [line((0, 0), (0.5 * dx, 0.5 * dy))]
            for k, half in ((0.5, 0.45), (0.72, 0.28), (0.94, 0.1)):
                gfx.append(line((k * dx - half * dy, k * dy - half * dx), (k * dx + half * dy, k * dy + half * dx)))
        else:
            gfx = [line((0, 0), (dx, dy)), line((0.6 * dx - 0.3 * dy, 0.6 * dy - 0.3 * dx), (dx, dy),
                                                (0.6 * dx + 0.3 * dy, 0.6 * dy + 0.3 * dx))]
        at = {"L": (-1.2, 0), "R": (1.2, 0), "U": (0, -1.6), "D": (0, 1.6)}[side]
        name = net.replace("+", "P").replace("_", "") + "_" + side
        out_side = {"L": "R", "R": "L", "U": "D", "D": "U"}[side]
        _power[key] = Symbol(name, [("1", net, "power_in", 0, 0, out_side)], gfx, (0, 0), at, "#PWR", power=True,
                             pin_len=0, val_just={"L": "right", "R": "left"}.get(side, ""))
    _pwr_n += 1
    s.place(_power[key], f"#PWR{_pwr_n:03d}", net, x, y)


FLAG = Symbol("PWR_FLAG", [("1", "pwr", "power_out", 0, 0, "U")],
              [line((0, 0), (0, 0.5), (-0.5, 0.9), (0, 1.3), (0.5, 0.9), (0, 0.5))], (0, 0), (0, 1.9), "#FLG",
              power=True, pin_len=0)


def stub(ref, num, net, length=7):
    """Short wire from a pin with the net's label, or a power symbol one unit away.

    @param ref, num Pin.  @param net Net name.  @param length Wire length.  @return None.
    """
    x, y, side = s.pin(ref, num)
    d = -1 if side == "L" else 1
    if net == "GND" or net.startswith("+"):
        s.wire((x, y), (x + d, y))
        power(net, side, x + d, y)
        return
    s.wire((x, y), (x + d * length, y))
    s.label(net, x + d * length, y, left=d > 0)


def stubs(ref, nets, length=7):
    """Stubs for several pins.  @param ref Reference.  @param nets {pin: net}.  @param length Wire length.
    @return None."""
    for num, net in nets.items():
        stub(ref, num, net, length)


# ------------------------------------------------------------------------------------------------ blocks
def block_power():
    """Battery input, reverse protection, fuse, switch, buck converter, E-stop loop.  @return None."""
    s.frame(6, 6, 104, 34, "POWER: battery → D1 → fuse → switch → 7.5 V buck and E-stop loop")
    s.place(conn("CONN_12V_IN", ["+", "-"], "R"), "J1", "12V IN (battery 12 V 2000 mAh)", 8, 13, SCREW.format(2),
            desc="Screw terminal 2-pin 5.08 mm")
    s.wire((15, 14), (20, 14))
    s.label("BAT_IN", 15.5, 14)
    stub("J1", 2, "GND")
    s.place(D_H, "D1", "1N5822", 20, 14, "Diode_THT:D_DO-201AD_P5.08mm_Vertical_AnodeUp",
            desc="Schottky diode 3 A 40 V, reverse-polarity protection")
    s.wire((23, 14), (29, 14))
    s.label("BAT_PROT", 23.5, 14)
    s.place(F_H, "F1", "2 A", 29, 14,
            "Fuse:Fuseholder_Clip-5x20mm_Littelfuse_100_Inline_P20.50x4.60mm_D1.30mm_Horizontal",
            desc="Fuse 5 x 20 mm with 2 PCB clips")
    s.wire((32, 14), (38, 14))
    s.label("FUSED", 33, 14)
    s.place(conn("CONN_PWR_SW", ["A", "B"], "L"), "J2", "PWR SW (rocker)", 39, 13, SCREW.format(2),
            desc="Screw terminal 2-pin 5.08 mm")
    s.wire((38, 15), (36, 15), (36, 18), (47, 18), (50, 18), (53, 18))
    s.junction(47, 18)
    s.junction(50, 18)
    s.wire((50, 18), (50, 16))
    power("+12V", "U", 50, 16)
    s.place(box("LM2596_module", 9, [(1, "IN+", "power_in"), (2, "IN-", "power_in")],
                [(3, "OUT+", "power_out"), (4, "OUT-", "passive")]),
            "U6", "LM2596 module, set to 7.5 V", 54, 17, "crane:LM2596_module",
            desc="LM2596 buck module 43.18 x 21.08 mm")
    stub("U6", 2, "GND")
    stub("U6", 3, "VIN_7V5")
    stub("U6", 4, "GND")
    s.place(conn("CONN_ESTOP", ["OUT", "RET"], "L"), "J3", "E-STOP (NC loop)", 54, 23, SCREW.format(2),
            desc="Screw terminal 2-pin 5.08 mm")
    s.wire((47, 18), (47, 24), (53, 24))
    s.wire((53, 25), (50, 25), (50, 29), (64, 29), (68, 29))
    s.wire((64, 29), (64, 28))
    power("+12V_MOT", "U", 64, 28)
    s.junction(64, 29)
    s.place(conn("CONN_MOTOR_12V", ["12V", "GND"], "L"), "J34", "MOTOR 12V (to L298N)", 69, 28, SCREW.format(2),
            desc="Screw terminal 2-pin 5.08 mm")
    stub("J34", 2, "GND")
    # E-stop sense divider
    power("+12V_MOT", "U", 84, 11)
    s.place(R_V, "R4", "10 kΩ", 84, 11, RES, desc="Resistor 1/4 W")
    s.place(R_V, "R5", "4.7 kΩ", 84, 14, RES, desc="Resistor 1/4 W")
    s.wire((84, 14), (90, 14))
    s.junction(84, 14)
    s.label("ESTOP_A3", 90, 14, left=True)
    power("GND", "D", 84, 17)
    s.text("3.8 V released, 0 V pressed", 80, 20)
    # 5 V bulk capacitor
    power("+5V", "U", 97, 11)
    s.place(CP_V, "C5", "10 µF 16 V", 97, 11, "Capacitor_THT:CP_Radial_D5.0mm_P2.00mm", desc="Electrolytic capacitor")
    power("GND", "D", 97, 13)
    for i, net in enumerate(("+12V", "+12V_MOT", "GND")):
        x = 84 + 6 * i
        s.wire((x, 26), (x, 27))
        power(net, "U", x, 26) if net != "GND" else power(net, "R", x, 26)
        s.place(FLAG, f"#FLG{i + 1:02d}", "PWR_FLAG", x, 27)
    s.text("PWR_FLAG: only for KiCad's rule check", 82, 31)
    s.text("Motor current: J1, D1, F1, J2, J3, J34 only.\nWide tracks; GND star at J34.", 8, 22)
    s.text("Set U6 to 7.5 V BEFORE plugging in the Nano.\nNever the battery and the 12 V jack together on J1.", 8, 27)


def block_motor():
    """Top limit switch in IN1, control header and the L298N module.  @return None."""
    s.frame(107, 6, 160, 34, "MOTOR DRIVER")
    s.place(conn("CONN_TOP_LIMIT", ["COM", "NC"], "L"), "J14", "TOP LIMIT (NC)", 120, 11, SCREW.format(2),
            desc="Screw terminal 2-pin 5.08 mm")
    stub("J14", 1, "IN1_D3")
    s.wire((119, 13), (116, 13), (116, 18), (120, 18), (131, 18))
    s.label("IN1_SW", 116.5, 18)
    s.junction(120, 18)
    s.place(R_V, "R6", "10 kΩ", 120, 18, RES, desc="Resistor 1/4 W")
    power("GND", "D", 120, 21)
    s.place(conn("CONN_L298N_SIGNALS", ["ENA", "IN1", "IN2"], "L"), "J15", "TO L298N", 132, 16, HEAD.format(3),
            desc="Pin header 1x3 2.54 mm")
    s.wire((123, 17), (127, 17), (131, 17))
    s.label("ENA_D5", 123, 17)
    s.junction(127, 17)
    s.wire((127, 17), (127, 20))
    s.place(R_V, "R14", "10 kΩ", 127, 20, RES, desc="Resistor 1/4 W")
    power("GND", "D", 127, 23)
    s.wire((128, 19), (131, 19))
    s.label("IN2_D2", 128, 19)
    s.place(box("L298N_module", 8, [(1, "+12V", "power_in"), (2, "GND", "power_in"), (3, "ENA", "input"),
                                    (4, "IN1", "input"), (5, "IN2", "input")],
                [(6, "OUT1", "output"), (7, "OUT2", "output"), (8, "5V", "passive")]),
            "U4", "L298N module", 147, 11, on_board=False, desc="L298N module 43 x 43 mm, wired by cables")
    stubs("U4", {1: "+12V_MOT", 2: "GND", 3: "ENA_D5", 4: "IN1_SW", 5: "IN2_D2"}, 7)
    s.nc("U4", 6, 7, 8)
    s.text("U4 is wired by cables (J15, J34), not by tracks.\nMotor M1 / M2 on OUT1 / OUT2,\n100 nF across the motor. "
           "ENA jumper off.", 134, 29)
    s.text("R6, R14: motor off while\nthe Nano is in reset.", 109, 28)


def block_analog():
    """Load cell amplifier: AD620, LM358 reference follower, RC filter.  @return None."""
    s.frame(6, 37, 55, 79, "LOAD CELL AMPLIFIER")
    s.place(conn("CONN_LOAD_CELL", ["E+", "E-", "S-", "S+"], "R"), "J7", "LOAD CELL", 8, 47, SCREW.format(4),
            desc="Screw terminal 4-pin 5.08 mm")
    stub("J7", 1, "+5V")
    stub("J7", 2, "GND")
    s.place(box("AD620", 8, [(1, "RG", "passive"), (8, "RG", "passive"), (2, "-IN", "input"), (3, "+IN", "input")],
                [(7, "+VS", "power_in"), (6, "OUT", "output"), (5, "REF", "input"), (4, "-VS", "power_in")]),
            "U1", "AD620AN", 27, 47, DIP, desc="Instrumentation amplifier DIP-8 + socket")
    s.place(R_V, "RG1", "180 Ω", 20, 46, RES, desc="Resistor 1/4 W, 1 % (gain 275)")
    s.wire((20, 46), (24, 46), (24, 48), (26, 48))
    s.wire((20, 49), (26, 49))
    s.wire((15, 50), (26, 50))
    s.label("LC_S-", 21, 50)
    s.wire((15, 51), (26, 51))
    s.label("LC_S+", 21, 51)
    stub("U1", 7, "+5V")
    stub("U1", 4, "GND")
    s.wire((36, 49), (42, 49))
    s.label("AMP_OUT", 37.5, 49)
    s.place(R_H, "R3", "16 kΩ", 42, 49, RES, desc="Resistor 1/4 W")
    s.wire((45, 49), (47, 49), (53, 49))
    s.label("LOAD_A1", 53, 49, left=True)
    s.junction(47, 49)
    s.wire((47, 49), (47, 50))
    s.place(C_V, "C3", "1 µF film", 47, 50, "Capacitor_THT:C_Rect_L7.2mm_W4.5mm_P5.00mm_FKS2_FKP2_MKS2_MKP2",
            desc="Film capacitor 5 mm pitch")
    power("GND", "D", 47, 52)
    # reference: divider + follower, unused half tied off
    s.place(box("LM358", 8, [(3, "+INA", "input"), (2, "-INA", "input"), (5, "+INB", "input"), (6, "-INB", "input")],
                [(8, "V+", "power_in"), (1, "OUTA", "output"), (4, "GND", "power_in"), (7, "OUTB", "output")]),
            "U2", "LM358", 25, 58, DIP, desc="Dual op-amp DIP-8 + socket")
    power("+5V", "U", 11, 56)
    s.place(R_V, "R1", "2.2 kΩ", 11, 56, RES, desc="Resistor 1/4 W")
    s.place(R_V, "R2", "1 kΩ", 11, 59, RES, desc="Resistor 1/4 W")
    power("GND", "D", 11, 62)
    s.junction(11, 59)
    s.wire((11, 59), (24, 59))
    s.label("REF_DIV", 14, 59)
    stub("U2", 8, "+5V")
    stub("U2", 4, "GND")
    stub("U2", 5, "GND")
    s.wire((36, 50), (40, 50), (40, 60), (35, 60), (34, 60))
    s.junction(40, 60)
    s.wire((40, 60), (40, 66), (17, 66), (17, 60), (24, 60))
    s.label("REF_1V56", 25, 66)
    s.wire((34, 62), (36, 62), (36, 65), (19, 65), (19, 62), (24, 62))
    s.label("U2B_OFF", 20, 65)
    for x, ref, of in ((44, "C1", "U1 pins 7-4"), (50, "C2", "U2 pins 8-4")):
        power("+5V", "U", x, 60)
        s.place(C_V, ref, "100 nF", x, 60, "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P2.50mm", desc=f"Ceramic capacitor at {of}")
        power("GND", "D", x, 62)
    s.text("C1 at U1 pins 7-4, C2 at U2 pins 8-4,\nright beside the chips.", 38, 70)
    s.text("Gain = 1 + 49.4 k / 180 = 275.  REF = 5 V × 1 / 3.2 = 1.56 V.\n"
           "Filter 16 k + 1 µF ≈ 10 Hz.  E+ red, E- black, S- white, S+ green.\n"
           "Keep this block away from the motor tracks.", 8, 77)


def block_nano():
    """Arduino Nano with every signal on a named net.  @return None."""
    s.frame(58, 37, 104, 79, "ARDUINO NANO (pins as in config.h)")
    left = [(30, "VIN", "power_in"), (27, "5V", "power_out"), (4, "GND", "power_in"), (29, "GND", "passive"),
            (19, "A0", "bidirectional"), (20, "A1", "bidirectional"), (21, "A2", "bidirectional"),
            (22, "A3", "bidirectional"), (23, "A4 SDA", "bidirectional"), (24, "A5 SCL", "bidirectional"),
            (25, "A6", "input"), (26, "A7", "input"), (18, "AREF", "passive"), (17, "3V3", "passive"),
            (28, "RST", "input")]
    right = [(2, "D0 RX", "bidirectional"), (1, "D1 TX", "bidirectional")]
    right += [(n + 3, f"D{n}", "bidirectional") for n in range(2, 14)] + [(3, "RST", "input")]
    s.place(box("Arduino_Nano", 14, left, right, pitch=2), "U3", "Arduino Nano (ATmega328P)", 74, 43,
            "Module:Arduino_Nano", desc="Arduino Nano + 2 sockets 1x15 2.54 mm")
    stubs("U3", {30: "VIN_7V5", 27: "+5V", 4: "GND", 29: "GND", 19: "A0", 20: "LOAD_A1", 21: "IR_A2", 22: "ESTOP_A3",
                 23: "SDA", 24: "SCL", 25: "A6", 26: "A7"})
    stubs("U3", {5: "IN2_D2", 6: "IN1_D3", 7: "TRIG_D4", 8: "ENA_D5", 9: "BUZZ_D6", 10: "ENCA_D7", 11: "BT_RX_D8",
                 12: "BT_TX_D9", 13: "ENCB_D10", 14: "ECHO_D11", 15: "STOP_D12", 16: "D13"})
    s.nc("U3", 18, 17, 28, 2, 1, 3)
    s.text("D0 / D1 stay free: USB.", 60, 77)


def block_bluetooth():
    """HC-05 on its socket with the 5 V to 3.3 V divider.  @return None."""
    s.frame(6, 82, 55, 111, "BLUETOOTH (HC-05)")
    names = [(1, "STATE", "passive"), (2, "RXD", "input"), (3, "TXD", "output"), (4, "GND", "power_in"),
             (5, "VCC", "power_in"), (6, "EN", "passive")]
    s.place(box("HC-05", 9, names, pitch=2), "U7", "HC-05 on 1x6 socket", 34, 87,
            "Connector_PinSocket_2.54mm:PinSocket_1x06_P2.54mm_Vertical", desc="HC-05 module (ZS-040) + socket 1x6")
    s.wire((8, 90), (14, 90))
    s.label("BT_TX_D9", 8, 90)
    s.place(R_H, "R10", "1 kΩ", 14, 90, RES, desc="Resistor 1/4 W")
    s.wire((17, 90), (19, 90), (33, 90))
    s.label("BT_RXD_3V3", 21, 90)
    s.junction(19, 90)
    s.place(R_V, "R11", "2 kΩ", 19, 90, RES, desc="Resistor 1/4 W")
    power("GND", "D", 19, 93)
    stubs("U7", {3: "BT_RX_D8", 4: "GND", 5: "+5V"})
    s.nc("U7", 1, 6)
    s.text("D9 is 5 V, HC-05 RXD takes 3.3 V: 5 × 2 / 3 = 3.3 V.\nTXD (3.3 V) goes straight to D8.", 8, 108)


def block_sensors():
    """Sensor connectors, encoder pull-ups and the spare pins.  @return None."""
    s.frame(58, 82, 104, 111, "SENSOR CONNECTORS")
    s.place(conn("CONN_HC-SR04", ["VCC", "TRIG", "ECHO", "GND"], "R"), "J17", "HC-SR04", 60, 88, XH.format(4),
            desc="JST-XH 4-pin")
    stubs("J17", {1: "+5V", 2: "TRIG_D4", 3: "ECHO_D11", 4: "GND"}, 6)
    s.place(conn("CONN_IR_TOP", ["VCC", "GND", "OUT"], "R"), "J18", "IR TOP", 60, 99, XH.format(3), desc="JST-XH 3-pin")
    stubs("J18", {1: "+5V", 2: "GND", 3: "IR_A2"}, 6)
    s.place(conn("CONN_ENCODER", ["5V", "GND", "A", "B"], "R"), "J19", "ENCODER", 80, 88, XH.format(4),
            desc="JST-XH 4-pin")
    stubs("J19", {1: "+5V", 2: "GND"})
    s.wire((87, 91), (94, 91))
    s.wire((87, 92), (99, 92))
    s.label("ENCA_D7", 90.5, 91)
    s.label("ENCB_D10", 90.5, 92)
    for x, ref, y in ((94, "R12", 91), (99, "R13", 92)):
        power("+5V", "U", x, 86)
        s.place(R_V, ref, "4.7 kΩ", x, 86, RES, desc="Resistor 1/4 W")
        s.wire((x, 89), (x, y))
    s.place(conn("CONN_SPARE", ["D13", "A0", "A6", "A7", "GND"], "R"), "J24", "SPARE", 80, 99, HEAD.format(5),
            desc="Pin header 1x5 2.54 mm")
    stubs("J24", {1: "D13", 2: "A0", 3: "A6", 4: "A7", 5: "GND"}, 5)


def block_panel():
    """I2C headers for the control panel, and the parts in the panel lid (drawn, but not on this PCB).  @return None."""
    s.frame(107, 37, 160, 92, "CONTROL PANEL (I2C)")
    left = [("S1", "GND", "power_in"), ("S2", "VCC", "power_in"), ("S3", "SDA", "bidirectional"),
            ("S4", "SCL", "input")]
    right = [(4, "P0 (RS)", "bidirectional"), (5, "P1 (RW)", "bidirectional"), (6, "P2 (E)", "bidirectional"),
             (11, "P4 (D4)", "bidirectional"), (12, "P5 (D5)", "bidirectional"), (13, "P6 (D6)", "bidirectional"),
             (14, "P7 (D7)", "bidirectional")]
    s.place(box("HW061_module", 9, left, right), "U5", "HW-061 module (0x20)", 119, 42, on_board=False,
            desc="HW-061 PCF8574T I2C module in the panel lid, A0 A1 A2 bridged")
    stubs("U5", {"S1": "GND", "S2": "+5V", "S3": "SDA", "S4": "SCL"}, 5)
    stubs("U5", {4: "LIFT_P0", 5: "LOWER_P1", 6: "RESET_P2", 11: "MODE_P4", 12: "GREEN_P5", 13: "AMBER_P6",
                 14: "RED_P7"})
    for y, ref, value, net in ((42, "SW1", "LIFT (NO)", "LIFT_P0"), (46, "SW2", "LOWER (NO)", "LOWER_P1"),
                               (50, "SW3", "RESET (NO)", "RESET_P2"), (54, "SW4", "MODE key", "MODE_P4")):
        s.wire((139, y), (145, y))
        s.label(net, 139, y)
        s.place(SW_H, ref, value, 145, y, on_board=False, desc="Panel switch")
        s.wire((148, y), (150, y))
        power("GND", "R", 150, y)
    for y, n, value, net in ((58, 0, "green", "GREEN_P5"), (62, 1, "amber", "AMBER_P6"), (66, 2, "red", "RED_P7")):
        s.wire((133, y), (139, y))
        s.label(net, 133, y)
        s.place(R_H, f"R{7 + n}", "330 Ω", 139, y, on_board=False, desc="Resistor 1/4 W, in line with the panel LED")
        s.wire((142, y), (147, y))
        s.label(f"LED_{value[0].upper()}", 143, y)
        s.place(LED_H, f"D{2 + n}", value, 147, y, on_board=False, desc="Panel LED",
                ref_at=(1.5, -1.5))
        s.wire((150, y), (152, y))
        power("+5V", "R", 152, y)
    for y, ref, value in ((56, "J25", "PANEL I2C (HW-061)"), (64, "J26", "LCD I2C (0x27)")):
        s.place(conn("CONN_I2C", ["GND", "VCC", "SDA", "SCL"], "R"), ref, value, 109, y, HEAD.format(4),
                desc="Pin header 1x4 2.54 mm")
        stubs(ref, {1: "GND", 2: "+5V", 3: "SDA", 4: "SCL"}, 5)
    s.place(conn("CONN_STOP", ["D12", "GND"], "L"), "J30", "STOP (NC)", 152, 72, HEAD.format(2),
            desc="Pin header 1x2 2.54 mm")
    stubs("J30", {1: "STOP_D12", 2: "GND"}, 6)
    s.place(conn("CONN_BUZZER", ["D6", "5V", "GND"], "L"), "J31", "BUZZER module", 152, 80, HEAD.format(3),
            desc="Pin header 1x3 2.54 mm")
    stubs("J31", {1: "BUZZ_D6", 2: "+5V", 3: "GND"}, 6)
    s.text("U5, SW1-SW4, R7-R9, D2-D4 are in the panel lid, not on this PCB.\nU5 pins 4-14 = its 16-pin LCD row; "
           "3, 15, 16 stay open.\nBridge A0, A1, A2 on U5 (0x20). LCD stays 0x27.\n"
           "Key closed = REMOTE, open = LOCAL. LEDs: LOW = on.\nSTOP opens when pressed (or wire broken) = stop.",
           109, 77)


def block_holes():
    """Mounting holes.  @return None."""
    s.frame(107, 94, 160, 99, "")
    for i in range(8):
        s.place(HOLE, f"H{i + 1}", "board M3" if i < 4 else "L298N M3", 109 + 6.5 * i, 97,
                "MountingHole:MountingHole_3.2mm_M3_Pad" if i < 4 else "MountingHole:MountingHole_3.5mm",
                desc="M3 hole" if i < 4 else "M3 hole, 3.5 mm: L298N holes are 37 x 37 mm +/- 0.3", bom=False)


def write_buck_footprint():
    """Writes ../crane.pretty/LM2596_module.kicad_mod: the 4 corner pads of the buck module, origin at its centre.

    Dimensions from docs/datasheets/LM2596S-DC-DC.pdf (Handsontec): board 43.18 x 21.082, pads 39.497 x 17.145 apart,
    two holes 6.604 / 2.54 from the edges (drawn on the Fab layer only: the module is held by its 4 soldered pins).
    @return None.
    """
    w, h, px, py = 43.18 / 2, 21.082 / 2, 39.497 / 2, 17.145 / 2
    pads = (("1", "IN+", -px, -py), ("2", "IN-", -px, py), ("3", "OUT+", px, -py), ("4", "OUT-", px, py))
    stroke = "(stroke (width {}) (type solid))"
    out = ['(footprint "LM2596_module" (version 20240108) (generator "make_schematic") (layer "F.Cu")',
           '  (descr "LM2596 buck module 43.18 x 21.08 mm on 4 pins, IN on the left, + pads on the upper edge")',
           '  (attr through_hole)',
           f'  (fp_text reference "REF**" (at 0 {-h - 1.5:.3f}) (layer "F.SilkS") '
           '(effects (font (size 1 1) (thickness 0.15))))',
           f'  (fp_text value "LM2596_module" (at 0 {h + 1.5:.3f}) (layer "F.Fab") '
           '(effects (font (size 1 1) (thickness 0.15))))']
    for layer, grow, width in (("F.SilkS", 0.11, 0.12), ("F.Fab", 0, 0.1), ("F.CrtYd", 0.25, 0.05)):
        out.append(f'  (fp_rect (start {-w - grow:.3f} {-h - grow:.3f}) (end {w + grow:.3f} {h + grow:.3f}) '
                   f'{stroke.format(width)} (fill none) (layer "{layer}"))')
    for cx, cy in ((-w + 6.604, -h + 2.54), (w - 6.604, h - 2.54)):
        out.append(f'  (fp_circle (center {cx:.3f} {cy:.3f}) (end {cx + 1.5:.3f} {cy:.3f}) {stroke.format(0.1)} '
                   '(fill none) (layer "F.Fab"))')
    for num, name, x, y in pads:
        out.append(f'  (fp_text user "{name}" (at {x * 0.82:.3f} {y:.3f}) (layer "F.SilkS") '
                   '(effects (font (size 0.8 0.8) (thickness 0.12))))')
        out.append(f'  (pad "{num}" thru_hole {"rect" if num == "1" else "circle"} (at {x:.4f} {y:.4f}) '
                   '(size 2.4 2.4) (drill 1.2) (layers "*.Cu" "*.Mask"))')
    (OUT / "crane.pretty").mkdir(exist_ok=True)
    (OUT / "crane.pretty" / "LM2596_module.kicad_mod").write_text("\n".join(out) + "\n)\n", encoding="utf-8",
                                                                  newline="\n")
    (OUT / "fp-lib-table").write_text('(fp_lib_table\n  (version 7)\n  (lib (name "crane")(type "KiCad")(uri '
                                      '"${KIPRJMOD}/crane.pretty")(options "")(descr "Crane board footprints"))\n)\n',
                                      encoding="utf-8", newline="\n")


def main():
    """Builds the sheet and writes every project file.  @return None."""
    for block in (block_power, block_motor, block_analog, block_nano, block_bluetooth, block_sensors, block_panel,
                  block_holes):
        block()
    write_buck_footprint()
    s.write(OUT, "Crane Overload: controller board (Arduino Nano)", "A", "2026-12-22",
            ["MCT332s Fall 2026, Ain Shams", "2 layers, 120 × 90 mm", "Wiring: docs/exp/01-09"])
    (OUT / "sym-lib-table").write_text('(sym_lib_table\n  (version 7)\n  (lib (name "crane")(type "KiCad")(uri '
                                       '"${KIPRJMOD}/crane.kicad_sym")(options "")(descr "Crane board symbols"))\n)\n',
                                       encoding="utf-8", newline="\n")
    pro = OUT / f"{SHEET}.kicad_pro"
    if not pro.exists():                             # make_board.py keeps the board rules in it
        pro.write_text(json.dumps({"meta": {"filename": pro.name, "version": 1}, "sheets": [[s.root, "Root"]],
                                   "text_variables": {}}, indent=2) + "\n", encoding="utf-8")
    groups = {}
    for ref, value, desc, fp, on_board in s.bom:
        key = (value, desc, fp or ("to measure" if on_board else "none"), "yes" if on_board else "no (wired)")
        groups.setdefault(key, []).append(ref)
    with open(OUT / "bom.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["Qty", "References", "Value", "Description", "Footprint", "Soldered on the PCB"])
        for (value, desc, fp, brd), refs in groups.items():
            w.writerow([len(refs), " ".join(refs), value, desc, fp, brd])
    print("wrote", OUT / f"{SHEET}.kicad_sch", len(s.refs), "symbols")


if __name__ == "__main__":
    main()
