"""Builds the Wokwi simulation of the whole crane in tools/wokwi/project/.

Run from the repo root:  python tools/wokwi/make_project.py
The project folder then holds everything Wokwi needs, flat (as the web editor wants it):
    sketch.ino + *.cpp / *.h   the real firmware from firmware/uno/crane_uno_m2 (config.h: HAS_LOAD_CELL forced to 1)
    *.chip.json / *.chip.c     custom parts for what Wokwi does not have (tools/wokwi/chips)
    diagram.json               every part and wire, same pins as docs/exp/01-overview-power-and-pins.md
    libraries.txt              AltSoftSerial
See tools/wokwi/README.md for how to load it and what to try.
"""

import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
FIRMWARE = ROOT / "firmware" / "uno" / "crane_uno_m2"
OUT = HERE / "project"

# ------------------------------------------------------------------ parts: (id, type, top, left, attrs)
PARTS = [
    ("uno", "wokwi-arduino-uno", 0, 0, {}),
    # HC-05 + phone app stand-in, with the app's buttons
    ("app", "chip-hc05app", -330, -420, {}),
    ("bLift", "wokwi-pushbutton", -420, -180, {"color": "green", "label": "LIFT", "bounce": "0"}),
    ("bLower", "wokwi-pushbutton", -350, -180, {"color": "blue", "label": "LOWER", "bounce": "0"}),
    ("bStop", "wokwi-pushbutton", -280, -180, {"color": "red", "label": "STOP (app)", "bounce": "0"}),
    ("bGo", "wokwi-pushbutton", -420, -80, {"color": "yellow", "label": "GO", "bounce": "0"}),
    ("bReset", "wokwi-pushbutton", -350, -80, {"color": "white", "label": "RESET", "bounce": "0"}),
    ("bTare", "wokwi-pushbutton", -280, -80, {"color": "grey", "label": "TARE", "bounce": "0"}),
    # sensors on the left
    ("load", "chip-loadcell", -80, -420, {}),
    ("ir", "chip-irtop", 60, -420, {}),
    ("sonar", "chip-sonar", 190, -420, {}),
    # motor power + drive on the right
    ("estop", "wokwi-slide-switch", -300, 360, {}),
    ("drv", "chip-l298n", -200, 380, {}),
    ("hoist", "chip-hoist", -200, 600, {}),
    # control panel below
    ("lcd", "wokwi-lcd1602", 330, -60, {"pins": "i2c"}),
    ("pcf", "chip-pcf8574", 330, 420, {}),
    ("pLift", "wokwi-pushbutton", 300, 640, {"color": "green", "label": "panel LIFT", "bounce": "0"}),
    ("pLower", "wokwi-pushbutton", 360, 640, {"color": "blue", "label": "panel LOWER", "bounce": "0"}),
    ("pReset", "wokwi-pushbutton", 420, 640, {"color": "white", "label": "panel RESET", "bounce": "0"}),
    ("mode", "wokwi-slide-switch", 490, 650, {}),
    ("rG", "wokwi-resistor", 560, 620, {"value": "330"}),
    ("rA", "wokwi-resistor", 600, 620, {"value": "330"}),
    ("rR", "wokwi-resistor", 640, 620, {"value": "330"}),
    ("ledG", "wokwi-led", 530, 760, {"color": "green"}),
    ("ledA", "wokwi-led", 570, 760, {"color": "orange"}),
    ("ledR", "wokwi-led", 610, 760, {"color": "red"}),
    ("stop", "wokwi-pushbutton", 240, 330, {"color": "red", "label": "panel STOP", "bounce": "0"}),
    ("buzzer", "wokwi-buzzer", 210, 230, {}),
]

V5, GND = "uno:5V", "uno:GND.2"

# ------------------------------------------------------------------ wires: (from, to, colour)
WIRES = [
    # HC-05 (AltSoftSerial D8 RX / D9 TX; the real 1 k / 2 k divider on D9 is not needed in the simulator)
    ("app:VCC", V5, "red"), ("app:GND", GND, "black"),
    ("app:TXD", "uno:8", "green"), ("uno:9", "app:RXD", "orange"),
    ("app:LIFT", "bLift:1.l", "green"), ("bLift:2.l", GND, "black"),
    ("app:LOWER", "bLower:1.l", "blue"), ("bLower:2.l", GND, "black"),
    ("app:STOP", "bStop:1.l", "red"), ("bStop:2.l", GND, "black"),
    ("app:GO", "bGo:1.l", "gold"), ("bGo:2.l", GND, "black"),
    ("app:RESET", "bReset:1.l", "gray"), ("bReset:2.l", GND, "black"),
    ("app:TARE", "bTare:1.l", "gray"), ("bTare:2.l", GND, "black"),
    # load cell + AD620 -> A1 (16 k / 1 uF filter not modelled)
    ("load:VCC", V5, "red"), ("load:GND", GND, "black"), ("load:OUT", "uno:A1", "blue"),
    # IR top sensor -> A2 (active LOW)
    ("ir:VCC", V5, "red"), ("ir:GND", GND, "black"), ("ir:OUT", "uno:A2", "cyan"),
    # HC-SR04 under the basket: Trig D4, Echo D11
    ("sonar:VCC", V5, "red"), ("sonar:GND", GND, "black"),
    ("uno:4", "sonar:TRIG", "orange"), ("sonar:ECHO", "uno:11", "green"),
    # E-STOP: common -> L298N 12V and the A3 sense; side 1 = motor power on (5 V stands in for 12 V), side 3 = off
    ("estop:1", V5, "red"), ("estop:3", GND, "black"),
    ("estop:2", "drv:12V", "red"), ("estop:2", "uno:A3", "cyan"),
    # L298N: ENA D5 (PWM), IN2 D2, IN1 from D3 through the top limit switch (inside the hoist part)
    ("uno:5", "drv:ENA", "orange"), ("uno:2", "drv:IN2", "blue"),
    ("uno:3", "hoist:LS_COM", "gold"), ("hoist:LS_NC", "drv:IN1", "gold"),
    ("drv:GND", GND, "black"),
    ("drv:OUT1", "hoist:M1", "red"), ("drv:OUT2", "hoist:M2", "white"),
    # encoder A -> D7, B -> D10
    ("hoist:VCC", V5, "red"), ("hoist:GND", GND, "black"),
    ("hoist:ENC_A", "uno:7", "gold"), ("hoist:ENC_B", "uno:10", "green"),
    # simulator-only link: hook height to the IR and ultrasonic parts
    ("hoist:ENC_A", "ir:ENC_A", "violet"), ("hoist:ENC_B", "ir:ENC_B", "violet"),
    ("hoist:ENC_A", "sonar:ENC_A", "violet"), ("hoist:ENC_B", "sonar:ENC_B", "violet"),
    # control panel: I2C on A4 / A5
    ("lcd:VCC", V5, "red"), ("lcd:GND", GND, "black"),
    ("lcd:SDA", "uno:A4", "blue"), ("lcd:SCL", "uno:A5", "gold"),
    ("pcf:VCC", V5, "red"), ("pcf:GND", GND, "black"),
    ("pcf:SDA", "uno:A4", "blue"), ("pcf:SCL", "uno:A5", "gold"),
    ("pcf:A0", GND, "black"), ("pcf:A1", GND, "black"), ("pcf:A2", GND, "black"),
    ("pcf:P0", "pLift:1.l", "green"), ("pLift:2.l", GND, "black"),
    ("pcf:P1", "pLower:1.l", "blue"), ("pLower:2.l", GND, "black"),
    ("pcf:P2", "pReset:1.l", "gray"), ("pReset:2.l", GND, "black"),
    ("pcf:P4", "mode:2", "purple"), ("mode:1", GND, "black"),
    ("pcf:P5", "rG:1", "green"), ("rG:2", "ledG:C", "green"), ("ledG:A", V5, "red"),
    ("pcf:P6", "rA:1", "orange"), ("rA:2", "ledA:C", "orange"), ("ledA:A", V5, "red"),
    ("pcf:P7", "rR:1", "red"), ("rR:2", "ledR:C", "red"), ("ledR:A", V5, "red"),
    # STOP on D12 (the real one is NC; Wokwi buttons are NO), buzzer on D6
    ("uno:12", "stop:1.l", "orange"), ("stop:2.l", GND, "black"),
    ("uno:6", "buzzer:2", "purple"), ("buzzer:1", GND, "black"),
]


def diagram():
    """Builds the diagram.json object.

    @return dict in Wokwi's diagram format.
    """
    parts = [{"type": t, "id": i, "top": top, "left": left, "attrs": attrs} for i, t, top, left, attrs in PARTS]
    return {"version": 1, "author": "Crane Overload (MCT332s)", "editor": "wokwi", "parts": parts,
            "connections": [[a, b, c, []] for a, b, c in WIRES], "dependencies": {}}


def patch(path, old, new):
    """Replaces one exact piece of text in a copied firmware file (fails loudly if it is not there once).

    @param path File to change.
    @param old Text that must occur exactly once.
    @param new Replacement.
    @return None.
    """
    text = path.read_text(encoding="utf-8")
    assert text.count(old) == 1, f"{old!r} not found exactly once in {path.name}"
    path.write_text(text.replace(old, new), encoding="utf-8")


def build():
    """Writes tools/wokwi/project/ from the firmware, the custom chips and the diagram.

    @return None.
    """
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for f in sorted(FIRMWARE.iterdir()):
        if f.suffix in (".cpp", ".h"):
            shutil.copyfile(f, OUT / f.name)
        elif f.suffix == ".ino":
            shutil.copyfile(f, OUT / "sketch.ino")
    cfg = (OUT / "config.h").read_text(encoding="utf-8")
    cfg, n = re.subn(r"#define HAS_LOAD_CELL \d", "#define HAS_LOAD_CELL 1", cfg)
    assert n == 1, "HAS_LOAD_CELL not found in config.h"
    (OUT / "config.h").write_text(cfg, encoding="utf-8")
    # Wokwi has no Timer1 input capture, so AltSoftSerial cannot receive on D8: use the sim receiver (sim/).
    patch(OUT / "app_link.cpp", "#include <AltSoftSerial.h>", '#include "sim_bt_serial.h"')
    patch(OUT / "app_link.cpp", "AltSoftSerial bt;", "SimBtSerial bt;")
    patch(OUT / "ultrasonic.cpp", "ISR(PCINT0_vect) {", "void ultrasonic_echo_isr() {")
    for f in sorted((HERE / "sim").iterdir()):
        shutil.copyfile(f, OUT / f.name)
    for f in sorted((HERE / "chips").iterdir()):
        shutil.copyfile(f, OUT / f.name)
    (OUT / "diagram.json").write_text(json.dumps(diagram(), indent=2) + "\n", encoding="utf-8")
    (OUT / "libraries.txt").write_text("# Wokwi Library List\nAltSoftSerial\n", encoding="utf-8")
    print("wrote", OUT, "with", len(list(OUT.iterdir())), "files")


if __name__ == "__main__":
    build()
