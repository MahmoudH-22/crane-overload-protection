# Crane Overload in the Wokwi simulator

Runs the **real Uno firmware** (`firmware/uno/crane_uno_m2`) on a virtual Arduino Uno in the browser
([wokwi.com](https://wokwi.com)), wired exactly like `docs/wiring diagrams/full-crane-wiring.png`. Parts Wokwi does not
have are small custom chips in `chips/` that copy the real module's pins.

## Build and load

```
python tools/wokwi/make_project.py        # writes tools/wokwi/project/ (39 files)
```

1. Open <https://wokwi.com/projects/new/arduino-uno> (no account needed to run; sign in to save).
2. In the code panel, click the **▾** next to the file tabs → **Upload file(s)...**, select **every file** in
   `tools/wokwi/project/` and confirm.
3. The upload **does not replace** the two files the new project already has: open `project/sketch.ino` and
   `project/diagram.json` in a text editor, copy all, and paste each over the matching tab in Wokwi.
4. Click **▶ Start the simulation**. The first start compiles the firmware and the 7 chips (≈ 30 s).
5. Keep the Wokwi tab **in view**: a hidden or background tab runs the simulation at a few % of real time.

Run `make_project.py` again after changing the firmware, a chip or the wiring, and re-upload.

## Where to look

| Panel | Shows |
|---|---|
| **Serial Monitor** (under the diagram) | the firmware's own USB lines: `kg … max … IR … st … pwm … link ok/bad …`, every `EVENT`. Type `t`, `c 1000`, `s`, `x`, `p` like on the bench |
| **Chips Console** | what the phone app would see: live data once a second (`kg`, `h`, IR, state, `us`, obstacle), every ACK (OK / REFUSED + reason) and EVENT |
| Click a custom chip | its sliders: weight (kg), object under the load, IR trip height, jam, GO target, max load |

## What to try

Results from the run in wokwi.com on 20-12-2026 are in the last column.

| Do | Expect | Seen 20-12-2026 |
|---|---|---|
| Hold **LIFT** (app buttons, top left) | `st LIFTING`, `h` rises ≈ 45 mm/s; release → STOP, IDLE | ✓ ≈ 46 mm/s, `us` follows `h` |
| Hold LIFT to the top | IR trips at 340 mm (slider): `TOP`, LIFT refused `TOP` | ✓ stopped at 342 mm, `REFUSED TOP` |
| Hold **LOWER** | `st LOWERING`, `h` falls | ✓ |
| Object slider 40 mm at h ≈ 64 | `us` ≈ 24, OBSTACLE event, LOWER refused `OBSTACLE`; slider 0 → OBSTACLE_CLEARED | ✓ |
| Weight slider 1.7 kg | `OVERLOAD` event, LIFT refused `OVERLOAD`, RESET refused; 1.0 kg → RESET OK | ✓ event at 1.701 kg |
| Set GO target 150, press **GO** | moves up, slows near it, "Reached 150 mm", stops within 3 mm | ✓ stopped at 147.4 mm |
| Hoist chip: jam = 1, then LIFT | `JAM` event within ≈ 0.5 s; jam = 0 + RESET → IDLE | ✓ |
| E-STOP slide switch off while lifting | motor power cut: encoder stops → JAM (the firmware has no E-stop sense yet) | not run |
| Max slider 1.0 kg | `MAX_CHANGED` event, overload at 1.0 kg | not run |

Link over the whole run: 61 app lines received by the Uno, 0 bad; no bad checksum at the app part.

## What the simulation does not model

- **Voltages**: Wokwi is logic-level. The HC-05 1 k / 2 k divider, the 16 kΩ / 1 µF filter, the E-stop 10 k / 4.7 k
  divider and the encoder pull-ups are left out; the load-cell chip outputs the AD620 voltage directly
  (1.56 V + 0.2754 V per kg, the firmware's default calibration).
- **12 V**: the E-STOP switch feeds 5 V to the L298N part's 12V pin as "motor power on".
- **The HC-05** is merged with the phone app (`hc05app` chip): it sends the same `C,id,CMD*XX` lines as the app,
  with hold-to-run repeats every 250 ms, GOTO repeats, PING every second.
- **Hook height** reaches the IR and ultrasonic parts through simulator-only wires (violet): they count the encoder's
  A / B pulses like the Uno does (15 per mm, 0 at start).
- **AltSoftSerial cannot receive in Wokwi** (its AVR emulator has no Timer1 input capture). The project's copy of
  `app_link.cpp` therefore uses `sim_bt_serial.*` (from `sim/`): AltSoftSerial still sends on D9, D8 is decoded from
  pin-change edges, and the ultrasonic echo handler (same port-B interrupt) is called from there. The real firmware
  is not changed; `make_project.py` patches only the copy.
- **Not in the firmware yet** (wired, but nothing happens): LCD, PCF8574 buttons / MODE key / LEDs, panel STOP (D12),
  buzzer, E-stop sense (A3). Wokwi push buttons are normally open; the real STOP is NC.
- `config.h` is copied with `HAS_LOAD_CELL 1` (it is 0 on the bench right now).

## Files

| File | Part |
|---|---|
| `make_project.py` | builds `project/`: firmware copy (+ the two sim patches), chips, `diagram.json` (parts + every wire), `libraries.txt` |
| `sim/sim_bt_serial.*` | simulator-only HC-05 port: D8 receiver from pin-change edges, D9 sender through AltSoftSerial |
| `chips/l298n.chip.*` | L298N: OUT1 = IN1 · ENA, OUT2 = IN2 · ENA while 12V is on |
| `chips/hoist.chip.*` | GA25-370 + drum + hook: PWM duty → speed, quadrature encoder (15 / mm, A leads B lifting), top limit switch in the IN1 line, jam slider |
| `chips/irtop.chip.*` | FC-51 IR: OUT LOW above the trip height (height counted from the encoder lines) |
| `chips/sonar.chip.*` | HC-SR04 under the basket: echo = (h − object) × 5.83 µs, no echo under 20 mm (h from the encoder lines) |
| `chips/loadcell.chip.*` | load cell + AD620 + LM358 REF: weight slider → voltage on A1 |
| `chips/pcf8574.chip.*` | PCF8574 I/O expander at 0x20 |
| `chips/hc05app.chip.*` | HC-05 + phone app with LIFT / LOWER / STOP / GO / RESET / TARE buttons |
