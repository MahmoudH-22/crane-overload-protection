# Online wiring diagrams: who draws what

Goal: redraw the whole crane wiring in an online circuit tool, split into **4 diagrams (one per member)** plus
**one full-crane diagram** that merges them at the end. Every connection below comes from `docs/exp/01` … `07`;
read your part's file before you start (the "why" is there).

> **Draw the finished crane, not the bench (m2) wiring.** Use the pin map in `01-overview-power-and-pins.md`:
> Since 20-12-2026 the pin map follows the team's Simscuit design: L298N IN2 **D2**, IN1 **D3** (via the limit switch),
> ENA **D5**, encoder **D7 / D10**, load cell **A1**, IR **A2**, HC-05 **D8 / D9**, Echo **D11**.
> The m2 firmware already uses the load cell / IR / HC-05 pins.

---

## Which website

| Tool | Use it for | Notes |
|---|---|---|
| **Cirkit Designer** (app.cirkitdesigner.com, free account, runs in the browser) | **recommended** for these diagrams | Real-looking modules: Arduino Uno, HC-05, L298N, load cell, HC-SR04, I2C LCD and many more. Search the part library by name. |
| Tinkercad Circuits (tinkercad.com) | only if the course asks for Tinkercad, or to simulate Arduino code | Has the Uno, L293D, "DC Motor with Encoder", the 4-pin ultrasonic sensor, I2C LCD, buttons, LEDs, resistors, capacitors, piezo. Probably missing: HC-05, L298N, AD620, PCF8574 module, load cell, FC-51 IR, buck converter. Check the library first, then use the stand-ins below. |
| Fritzing (desktop app, not a website) | if the others are missing too many parts | Most modules exist as community `.fzpz` parts. |

**Everyone uses the same tool** so the diagrams can be merged. Decide together before starting.

### When a part is missing from the library

| Real part | Stand-in | Rule |
|---|---|---|
| L298N | L293D (Tinkercad) | same logic: EN = ENA, IN1, IN2, OUT1 / OUT2, motor supply = 12 V |
| GA25-370 with encoder | "DC Motor with Encoder" | 6 wires: motor + / −, encoder VCC / GND, channel A / B |
| AD620, LM358 | generic 8-pin IC (DIP-8) | label the pins exactly as in the tables below |
| HC-05, PCF8574, FC-51 IR, buck converter | a generic module / pin header with the same number of pins | label each pin |
| Load cell | 4 resistors in a bridge, or a 4-wire connector | label the wires red / black / green / white |

Whenever you use a stand-in, add a **note / text label with the real part name** next to it.

---

## Rules for every diagram (so they merge cleanly)

1. Each diagram has **its own Arduino Uno** plus its parts, with a **5 V rail (red)** and a **GND rail (black)** on a
   breadboard. Use only the Uno pins listed in your section.
2. **Wire colours:** red = 5 V, black = GND, **orange = 12 V**, white = motor leads, green = analog signals,
   blue = serial / I2C, yellow = other digital signals.
3. **Label every part** with its name and value (`R 10 kΩ`, `C 1 µF`, `AD620AN`, `RG 180 Ω`, `PCF8574 0x20`).
4. Put a **title** on the canvas: `Crane Overload – <diagram name> – <your name>`.
5. **Deliver:** (a) the share / view link of the project, (b) a PNG export (or full-screen screenshot) saved as
   `docs/wiring diagrams/online/<NN>-<name>.png` (e.g. `01-load-cell-ad620.png`), (c) the self-check at the end of your
   section ticked.
6. Don't change a pin. If something looks wrong, ask the team first; the firmware (`config.h`) and the docs must stay in
   step.

---

## The split

| # | Member | Diagram | Uno pins | Doc to read |
|---|---|---|---|---|
| 1 | **Ziad Hany** (2301401) | Load cell + AD620 + LM358 reference + RC filter | A1 | `04-load-cell-ad620.md` |
| 2 | **Abdulrahman Mohamed** (2400544) | Motor + L298N + encoder + top limit switch + 12 V power path | D2, D3, D5, D7, D10 | `05-motor-l298n-encoder.md`, `01` (power) |
| 3 | **Ahmed Hany** (2400311) | Control panel: LCD + PCF8574 + buttons / key / LEDs + STOP + buzzer + E-stop sense | A4, A5, D12, D6, A3 | `07-control-panel.md` |
| 4 | **Mahmoud Hisham** (2400844) | HC-05 + ultrasonic HC-SR04 + IR top sensor, **then the full-crane diagram (#5)** | D8, D9, D4, D11, A2 | `02`, `03`, `06`, `01` |

Diagram 4 is the lightest, so its owner also merges all five into the full-crane diagram once 1–3 are done.
Swap the names if you prefer; keep the split.

---

## Diagram 1 – Load cell + AD620 (Ziad)

**Parts:** Arduino Uno, 5 kg bar load cell (4 wires), AD620AN, LM358, resistors 180 Ω, 2.2 kΩ, 1 kΩ, 16 kΩ,
capacitors 100 nF, 1 µF (film), breadboard.

| From | To | Note |
|---|---|---|
| Load cell **red** (E+) | 5 V rail | bridge excitation |
| Load cell **black** (E−) | GND rail | |
| Load cell **green** (S+) | AD620 **pin 3** (+IN) | |
| Load cell **white** (S−) | AD620 **pin 2** (−IN) | |
| AD620 **pin 1** ↔ **pin 8** | **180 Ω** between them | RG, gain ≈ 275 |
| AD620 **pin 7** (+Vs) | 5 V rail | |
| AD620 **pin 4** (−Vs) | GND rail | single supply |
| **100 nF** | AD620 pin 7 ↔ pin 4, right at the chip | decoupling |
| 5 V rail → **2.2 kΩ** → node "REF" → **1 kΩ** → GND | divider, node = 1.56 V | |
| node "REF" | LM358 **pin 3** (+IN A) | |
| LM358 **pin 2** (−IN A) | LM358 **pin 1** (OUT A) | follower |
| LM358 **pin 1** (OUT A) | AD620 **pin 5** (REF) | buffered 1.56 V |
| LM358 **pin 8** / **pin 4** | 5 V / GND | supply |
| LM358 **pin 6** ↔ **pin 7**, **pin 5** → GND | unused half B as a grounded follower | |
| AD620 **pin 6** (OUT) → **16 kΩ** → node "A1" | RC filter | |
| node "A1" | Uno **A1** | |
| node "A1" → **1 µF** → GND | RC filter, ≈ 10 Hz | |
| Uno 5 V / GND | 5 V / GND rails | |

**Self-check:** ☐ green on pin 3, white on pin 2 ☐ RG across 1–8 ☐ REF comes from the LM358 output, **not** straight
from the divider ☐ 1 µF goes from the A1 node to GND (not in series) ☐ unused LM358 half tied off.

---

## Diagram 2 – Motor, driver, encoder, 12 V power (Abdulrahman)

**Parts:** Arduino Uno, L298N module, GA25-370 12 V 45:1 motor with Hall encoder (6 wires),
roller limit switch (COM / NC / NO), 12 V 2000 mAh battery, 1N5822 diode (D1), 2 A fuse, rocker power switch, E-stop (NC), buck
converter (set 7.5 V), resistors 2 × 4.7 kΩ, 2 × 10 kΩ, capacitor 100 nF (ceramic).

**Power path (orange wires):**

| From | To | Note |
|---|---|---|
| 12 V battery **+** | **D1 1N5822** → **2 A fuse** → **power switch** | D1 stripe (cathode) toward the fuse: blocks a reversed battery |
| after the power switch | (a) **buck converter IN+** and (b) **E-stop NC contact** | Uno stays powered when the E-stop is pressed |
| buck **OUT+** (7.5 V) / **OUT−** | Uno **VIN** (or barrel jack) / GND | never the Uno 5 V pin; never 5 V into VIN |
| E-stop NC, other side | **L298N +12V**; label this wire **"12 V after E-STOP"** | diagram 3 takes its E-stop sense from here |
| 12 V battery **−** | **L298N GND** | single ground point |
| L298N GND | Uno GND | common ground (one wire) |
| L298N **5V** terminal | **nothing** | 5V-EN jumper stays on |

**Control and motor:**

| From | To | Note |
|---|---|---|
| Uno **D5** | L298N **ENA** | PWM; ENA jumper removed |
| L298N **ENA** → **10 kΩ** (R14) → GND | pull-down: motor off while the Uno resets | |
| Uno **D3** | limit switch **COM**; switch **NC** → L298N **IN1** | top limit in the LIFT line |
| L298N **IN1** → **10 kΩ** → GND | pull-down: IN1 LOW when the switch opens | |
| Uno **D2** | L298N **IN2** | |
| L298N **OUT1** | motor **M1** (red) | no current sensor: a jam is detected from the encoder |
| L298N **OUT2** | motor **M2** (white) | |
| **100 nF** | across M1 ↔ M2 at the motor | spark suppression |
| Encoder **VCC** (blue) / **GND** (black) | 5 V / GND rails | never 12 V |
| Encoder **C1 / A** (yellow) | Uno **D7**, + **4.7 kΩ** to 5 V | pin-change interrupt |
| Encoder **C2 / B** (green) | Uno **D10**, + **4.7 kΩ** to 5 V | direction |

**Self-check:** ☐ motor leads only on OUT1 / OUT2 ☐ limit switch uses **NC**, with the 10 kΩ
pull-down on the IN1 side ☐ E-stop is only in the L298N's 12 V, not in the Uno's supply ☐ L298N 5 V terminal unused
☐ one GND wire from the L298N to the Uno.

---

## Diagram 3 – Control panel (Ahmed)

**Parts:** Arduino Uno, 16×2 LCD with I2C backpack, HW-061 module (PCF8574T I/O expander), push buttons LIFT / LOWER / RESET (NO),
STOP button (NC), 2-position key switch (MODE), LEDs green / amber / red, 3 × 330 Ω, active buzzer module, resistors
10 kΩ + 4.7 kΩ, a terminal labelled **"12 V after E-STOP"** (comes from diagram 2).

| From | To | Note |
|---|---|---|
| LCD **VCC / GND / SDA / SCL** | 5 V / GND / Uno **A4** / Uno **A5** | address **0x27** (set it if the tool asks) |
| PCF8574 **VCC / GND / SDA / SCL** | 5 V / GND / Uno **A4** / Uno **A5** | address **0x20**: A0, A1, A2 to GND (on the real HW-061: bridge the three pads) |
| PCF8574 **P0** | **LIFT** button → GND | pressed = LOW |
| PCF8574 **P1** | **LOWER** button → GND | |
| PCF8574 **P2** | **RESET** button → GND | |
| PCF8574 **P4** | **MODE key** → GND | closed = REMOTE, open = LOCAL |
| 5 V → **green LED** → 330 Ω → PCF8574 **P5** | LED on when P5 LOW | ready / link OK |
| 5 V → **amber LED** → 330 Ω → **P6** | | moving / near max |
| 5 V → **red LED** → 330 Ω → **P7** | | OVERLOAD / JAM / E-STOP |
| PCF8574 **P3** | nothing | on the HW-061 it only drives the backlight transistor |
| Uno **D12** | **STOP** (NC contact) → GND | `INPUT_PULLUP`; pressed or broken wire = HIGH |
| Uno **D6** | buzzer module **I/O**; buzzer VCC / GND → 5 V / GND | HIGH = beep |
| "12 V after E-STOP" → **10 kΩ** → node "A3" → **4.7 kΩ** → GND | E-stop sense, ≈ 3.8 V released | |
| node "A3" | Uno **A3** | |

**Self-check:** ☐ LCD and PCF8574 share the same two wires A4 / A5 ☐ LED anodes on 5 V, cathodes through 330 Ω to
the expander (sinking) ☐ STOP is the **NC** contact ☐ 10 kΩ on the 12 V side, 4.7 kΩ on the GND side (never 12 V
straight into A3).

---

## Diagram 4 – HC-05, ultrasonic, IR (Mahmoud)

**Parts:** Arduino Uno, HC-05 (ZS-040, 6 pins), resistors 1 kΩ + 2 kΩ (or 1 kΩ + 1 kΩ as built now), HC-SR04,
FC-51 IR module, a 4-core cable label for the HC-SR04 (it hangs under the basket).

| From | To | Note |
|---|---|---|
| HC-05 **VCC / GND** | 5 V / GND | |
| HC-05 **TXD** | Uno **D8** (AltSoftSerial RX) | direct, 3.3 V is read as HIGH |
| Uno **D9** (AltSoftSerial TX) → **1 kΩ** → node "RXD" → **2 kΩ** → GND | divider 5 V → 3.3 V | 1 kΩ on the Uno side |
| node "RXD" | HC-05 **RXD** | |
| HC-05 **EN**, **STATE** | nothing | |
| HC-SR04 **VCC / Trig / Echo / GND** | 5 V / Uno **D4** / Uno **D11** / GND | via the 4-core cable down the rope |
| IR **VCC / GND / OUT** | 5 V / GND / Uno **A2** | active LOW |

**Self-check:** ☐ divider the right way round (1 kΩ from D9, 2 kΩ to GND) ☐ TXD → D8 direct ☐ IR on A2 (not D2:
the L298N owns D2 / D3).

---

## Diagram 5 – Full crane (Mahmoud, after 1–4 are done)

1. Start from diagram 4, then copy in the parts of 1, 2 and 3 (or rebuild them) onto **one Uno**.
2. Check every Uno pin against the pin map in `01-overview-power-and-pins.md`: each pin used once, only **D13** free
   D0 / D1 stay free for USB.
3. **One ground point** at the L298N GND terminal; all module grounds on the Uno GND rail.
4. Add the **10 µF** across the Uno 5 V – GND, and the power path from diagram 2 (battery → D1 → fuse → switch → buck /
   E-stop).
5. Connect diagram 3's "12 V after E-STOP" terminal to diagram 2's wire of the same name.
6. Total 5 V load ≈ 250 mA (table in `01`): fine from USB on the bench, buck 7.5 V into the barrel jack standalone.
7. Export `05-full-crane.png`, and send the link to the team for a 10-minute review: each member checks their own part.

---

## Tracking

| # | Diagram | Owner | Link | PNG in repo | Reviewed by |
|---|---|---|---|---|---|
| 1 | Load cell + AD620 | Ziad | | ☐ | |
| 2 | Motor + power | Abdulrahman | | ☐ | |
| 3 | Control panel | Ahmed | | ☐ | |
| 4 | HC-05 + ultrasonic + IR | Mahmoud | | ☐ | |
| 5 | Full crane | Mahmoud | | ☐ | all |
