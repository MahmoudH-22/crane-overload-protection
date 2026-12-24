# Crane Overload: MCT332s (Fall 2026, Ain Shams)

Tabletop crane that weighs its load, stops before overload (1.5 kg), stops at the top of travel, and detects a jammed motor. Operated from a control panel or remotely from the phone app (course requirement: lift / lower / stop from the app + live readings).

Team: Mahmoud Hisham 2400844, Ziad Hany 2301401, Abdulrahman Mohamed 2400544, Ahmed Hany 2400311.

## System
```
Sensors → Arduino Uno (ALL safety logic, 50 ms loop)
           ⇅ AltSoftSerial D8/D9, 9600 baud, XOR-checksum lines (crane_link.h)
         HC-05 Bluetooth module (transparent serial, no decisions)
           ⇅ Bluetooth Classic SPP, ~10 m
         Flutter app (app/, Android): parses the lines itself (crane_link_codec.dart)

Development without the crane: Flutter app (Wi-Fi) ⇄ Mosquitto on the laptop ⇄ tools/crane_sim.py
```
- Since 21-11-2026 the HC-05 replaces the NodeMCU Wi-Fi/MQTT bridge (same Uno pins, same lines). The app does the
  NodeMCU's old job (line ⇄ topic + JSON) inside `BluetoothGateway`, so everything above the connection layer still
  speaks the MQTT contract below. HC-05 = Bluetooth Classic: **Android only** (iOS has no SPP).
- Sensors: load cell + AD620 (kg), IR module (top of travel), motor Hall encoder (hook height, mm; also the jam check), ultrasonic HC-SR04 under the basket pointing down (obstacle below the load). No current sensor (ACS712 dropped 22-12-2026): `a` stays in the contract (the simulator still sends it) but the crane always sends null, and the app has no current card.
- **The app never makes safety decisions.** The Uno enforces overload, top stop, jam and link loss; the app only shows state and sends requests the Uno may refuse.

## Repo layout
```
app/                Flutter app (crane_monitor)
tools/crane_sim.py  crane simulator (MQTT contract, keyboard-driven)
tools/mosquitto.conf  dev broker for the simulator: listener 1883 0.0.0.0, anonymous
tools/wokwi/         Wokwi simulation of the whole crane running the real m2 firmware: make_project.py builds project/
                     (firmware copy + diagram.json + chips), chips/ = custom parts (L298N, hoist + encoder, IR, HC-SR04,
                     load cell, PCF8574, HC-05 + app buttons), sim/ = D8 receiver (Wokwi has no Timer1 input capture)
firmware/uno/crane_uno_m2/        Uno m2 sketch (load cell + IR, link to the app via HC-05), one file per part:
    crane_uno_m2.ino  setup + loop schedule only     config.h       HAS_* flags, pins, limits, timing
    ir_sensor.*       IR top sensor (A2, debounce)   load_cell.*    load cell + AD620 on A1, EEPROM calibration
    crane_state.*     state + overload / JAM / TOP   commands.*     app commands and their rules
    motor.*           L298N hoist motor, auto-stops  encoder.*      Hall encoder -> h (PCINT on D7)
    ultrasonic.*      HC-SR04 us + obstacle (PCINT on D11, non-blocking)
    app_link.*        HC-05 link (L/A/E/S out, C in) usb_console.*  Serial Monitor t/c/s/x/p + status line
    crane_link.h      line format + checksum
firmware/uno/hc05_setup/          helper: AT commands to the HC-05 through the Uno (finds the baud, resets to slave 9600)
firmware/uno/crane_overload_m1/   milestone-1 sketch (sensors on USB only), kept for reference
firmware/uno/tests/               bench sketches: load_cell_ad620_test (calibration), ad620_probe_voltmeter (Uno as a 6-channel voltmeter),
                                  motor_encoder_test (L298N + encoder from the Serial Monitor; HAS_ENA / HAS_CURRENT flags)
firmware/nodemcu/crane_nodemcu/   old NodeMCU Wi-Fi bridge (replaced by the HC-05, kept for reference)
firmware/*/crane_link.h           Uno serial line protocol (two identical copies; Dart port in the app)
firmware/test/link_test.cpp       host unit tests for crane_link.h (g++)
mechanical/CAD/                   team's Inventor / SolidWorks files (never overwritten by file syncs)
mechanical/design/                offline 3D models (structure, printed-parts check, hoist drive simulation, hoist drive options A / B / C / D / D2, load cell Z-mount),
                                  shopping checklist + shopping list PDF
mechanical/stl/ (+ stl/STEP/)     print pack 00-08 (STL print-ready + editable STEP), 10_board_spacers (controller board, source/make_board_spacers.py), README (motor drive), README-printed-parts, PRINT-NOTES
mechanical/laser/                 laser pack (68 MDF pieces), files for the shop, cost workbook
mechanical/hoist-drive-v2.md      proposed hoist drive from store parts (steel shaft + KP08 + GT2 belt), not built
hardware/crane_controller/        controller board in KiCad 10: schematic, routed board (source/make_board.py + router.py), BOM, PDF. source/make_schematic.py generates it (do not
                                  rerun after hand edits), source/check_schematic.py checks the nets against docs/exp and redraws it
mechanical/dxf/, step/, bom.csv   older JGY-370 design exports (see Open items)
docs/               datasheets, rubrics, reports, session briefs, exp/ (wiring explanations), wiring diagrams/
docs/reports/images/              figures used in the reports
docs/archive/                     superseded files (old guide / handbook / chat summary, NodeMCU-era m1 firmware, old 3D model)
history/YYYY-MM/DD-MM-YYYY.md  daily log
```

## MQTT contract (source of truth: app, simulator and firmware must match)
The app's internal message contract on both links. Over Bluetooth the topics / JSON are produced by the app from the Uno lines (QoS, retain and Last Will do not apply; `crane/status` is generated by `BluetoothGateway`: online while valid lines arrive, offline after 2 s of silence, `fw` = `uno-bt`). With the simulator it is real MQTT:
Broker `tcp://<laptop-ip>:1883`, no TLS, no auth. UTF-8 JSON. QoS 0 live data, QoS 1 commands / events.

| Topic | Dir | QoS | Payload |
|---|---|---|---|
| `crane/live` | crane→app, ~5 Hz | 0 | `{"t":123456,"kg":1.234,"max":1.5,"h":212.5,"a":0.42,"top":false,"st":"LIFTING","mode":"REMOTE","src":"APP","us":180.0,"obs":false}` |
| `crane/cmd` | app→crane | 1 | `{"id":17,"cmd":"LIFT"}`; cmd ∈ LIFT, LOWER, GOTO (+`"value":200` mm), STOP, RESET, TARE, SET_MAX (+`"value":1.2`), PING |
| `crane/ack` | crane→app | 1 | `{"id":17,"ok":false,"reason":"OVERLOAD"}`; reasons OVERLOAD, JAM, TOP, ESTOP, LOCAL_MODE, BUSY, RANGE, OBSTACLE, NOT_FITTED |
| `crane/events` | crane→app | 1 | `{"t":123999,"type":"OVERLOAD","kg":1.53}`; types OVERLOAD, OVERLOAD_CLEARED, JAM, TOP, ESTOP, ESTOP_RELEASED, RESET, TARE, MAX_CHANGED, LINK_LOST, OBSTACLE, OBSTACLE_CLEARED |
| `crane/status` | crane→app, retained | 1 | `{"online":true,"fw":"m2.0","sensors":["kg","top"]}`; Last Will `{"online":false}` retained |

- `st`: IDLE | LIFTING | LOWERING | OVERLOAD | JAM | TOP | ESTOP. `mode`: LOCAL | REMOTE. `src`: APP | PANEL | NONE. `h`: 0 = table, ≈ 346 = top.
- `id` increments per message, int, wraps 65535 → 0.
- **Hold-to-run:** app repeats LIFT/LOWER every 250 ms while held; crane stops if no repeat within 600 ms, and stops app-started motion if no message at all for 2 s. App sends STOP on release, cancel, slide-off, app background, disconnect.
- **GOTO (go to height)** uses the same keep-alive as hold-to-run: the app repeats `{"cmd":"GOTO","value":<mm>}` every 250 ms for as long as the move should run (the user taps GO once; the app sends the repeats by itself until arrival, CANCEL/STOP, a blocked condition, app background or disconnect). The crane drives toward the target (slowing near it), stops by itself within 3 mm using the encoder, and stays stopped while repeats keep coming. Same 600 ms / 2 s timeouts; STOP on release. Target 5…346 mm, otherwise ack RANGE. Upward GOTO is refused like LIFT (OVERLOAD, TOP, JAM, ESTOP, LOCAL_MODE); downward like LOWER. A new value while moving retargets. No extra ack or event on arrival.
- **Obstacle under the load (ultrasonic):** `us` = distance below the basket in mm (null if no echo or closer than ~20 mm). The Uno compares it with the expected clearance from the encoder height: obstacle if `us` < `h` − 30 mm (or no echo) while `h` ≥ 50 mm. Set after 2 consecutive readings, cleared by itself after 0.5 s clear (no RESET). While `obs` is true: LOWER and downward GOTO are refused (`OBSTACLE`), and a lowering in progress stops at once (event OBSTACLE). LIFT stays allowed (except at the top, as always). `st` is unchanged (e.g. IDLE).
- **Partly built crane:** `h`, `a`, `us` are `null` when that sensor is not fitted. `crane/status.sensors` lists what is fitted: `kg`, `top`, `h`, `a`, `us`, `motor` (absent = not reported, assume all, e.g. the simulator). Without `motor`, LIFT / LOWER / GOTO are refused with `NOT_FITTED`. `online:false` when the Uno has been silent for 2 s (set by the app's `BluetoothGateway`; formerly the NodeMCU).
- (Old NodeMCU) PubSubClient publishes at QoS 0 only; the app subscribes at QoS 1 and works either way.
- PING every 1 s while connected.
- RESET accepted only below 95 % of max. TARE only when IDLE. SET_MAX 0.5…1.5 kg (crane clamps to 1.5; below 0.5 → RANGE).
- `ack` only for LIFT/LOWER refusals and RESET / TARE / SET_MAX results (simulator acks a repeated refusal at most once per second).
- MAX_CHANGED event: `kg` carries the new limit.
- (Old NodeMCU) Use MQTT keepalive ≈ 2 s on the crane side so the broker publishes the Last Will within ~3 s of a power cut.

## Uno serial link (`crane_link.h`), carried by the HC-05
AltSoftSerial 9600 (library "AltSoftSerial", pins fixed by it), Uno D8 (RX) ← HC-05 TXD, Uno D9 (TX) → 1 k → HC-05 RXD with 2 k to GND (3.3 V input), HC-05 VCC 5 V, common GND. Until 20-12-2026 it was SoftwareSerial on D10 / D11. Pair the HC-05 in Android settings (PIN 1234 / 0000).
Each line `<body>*XX\n` (XOR checksum, hex). Empty field = no value -> JSON null.
- Uno -> app: `L,t,kg,max,h,a,top,st,mode,src,us,obs` (200 ms) -> crane/live; `A,id,ok,reason` -> crane/ack; `E,t,type,kg` -> crane/events; `S,kg top ...` (2 s) -> crane/status sensors.
- App -> Uno: `C,id,CMD[,value]` (known commands only, id 0…65535, value with 3 decimals; PING included).
- Lines with a bad checksum or invalid fields are dropped (`CraneLinkCodec`, same checks as the C++ header). The app only translates; the Uno decides (overload latch, RESET < 95 %, TARE only IDLE, SET_MAX 0.5-1.5, NOT_FITTED).

## App (app/)
- Flutter 3.47 stable, Dart 3.13. Android first; runs on Windows / Linux desktop.
- Packages: flutter_riverpod 3, flutter_blue_classic 0.1 (HC-05, Android; asks for Bluetooth permissions itself), mqtt_client 10 (server client, simulator), fl_chart 1, shared_preferences, freezed 4 + json_serializable, go_router 18. Ask before adding others.
- Android: minSdk 24 (flutter_blue_classic); manifest declares BLUETOOTH_SCAN (neverForLocation) / BLUETOOTH_CONNECT (+ legacy ≤ 30) and INTERNET.
- Codegen: `dart run build_runner build` after editing any `@freezed` / JSON model.
- Feature-first clean architecture:
```
lib/app/        constants (topics, limits, timing), theme (StatusColors extension), router, app_shell (lifecycle STOP, alert vibration, keeps providers alive)
lib/core/       Result, Log, time utils, clock / ticker providers
lib/features/
  connection/   domain: BrokerSettings (+ LinkTransport bluetooth | mqtt, btAddress / btName), BrokerConnection,
                        MqttGateway (interface: topics + JSON, whatever the transport), BluetoothPort / BluetoothLink /
                        PairedDevice, SettingsRepository
                data: TransportGateway (routes to the chosen transport), BluetoothGateway (HC-05: lines <-> topics,
                      generated crane/status, reconnect back-off), CraneLinkCodec + ByteLineSplitter (Dart crane_link.h),
                      FlutterBluePort (plugin adapter), MqttService (simulator; back-off 1,2,4,8,15 s), PrefsSettingsRepository
                presentation: connect_screen (Crane = paired HC-05 picker / Simulator = broker form), connection_badge,
                              connection_providers
  telemetry/    domain: CraneLive, CraneStatus, CraneState/Mode/Source, LinkHealth rule, LoadLevel rule, CraneAlert rule, TelemetrySnapshot
                data: telemetry_repository (parseLive / parseStatus)
                presentation: dashboard_screen, dashboard_cards, weight_gauge, height_bar (+ target line), ir_sensor_indicator, sample_chart, state_chip, alert_banner
  control/      domain: CraneCommand + CommandIdGenerator, CommandAck, control_availability (pure rules)
                data: command_repository (hold-to-run timer, STOP on release, PING heartbeat, drop hold on disconnect)
                presentation: control_providers (ControlController, GoToTargetController), hold_button, stop_button, control_panel, max_load_slider, go_to_height_card
  events/       domain: CraneEvent; data: events_repository; presentation: events_screen, events_providers (last 200)
test/           parsing, Bluetooth link (codec + gateway with a fake port), transport routing, telemetry rules, control availability, hold-to-run timing, widget tests; test/live = real broker + sim (CRANE_SIM=1)
```
- Rules (all pure, unit-tested):
  - Link health: Live if `crane/live` ≤ 1 s old; Stale 1–3 s; Crane offline if `status.online=false` or > 3 s; Not connected if the link (Bluetooth or broker) is down.
  - Controls disabled when not connected, stale, offline, LOCAL, or ESTOP (STOP stays enabled whenever the link is up). LIFT disabled in OVERLOAD, JAM, TOP (or top sensor). LOWER disabled only in JAM. RESET only in OVERLOAD/JAM. TARE only IDLE.
  - If a held direction becomes disabled (overload, stale…), the app releases the hold and sends STOP.
  - LIFT (and upward GO) is also disabled when `kg` > `max` ("Load above max"), even before the crane latches OVERLOAD.
  - GO (go to height) is **tap-once**: tap GO → the app keeps sending GOTO by itself; the button turns into CANCEL. Disabled with no target ("Pick a height") or within 3 mm ("At target"); otherwise follows the LIFT rule for targets above the hook and the LOWER rule below (so: no object under the load when going down, load not above max / no OVERLOAD / not at top when going up, no JAM, ESTOP, LOCAL, stale data). If any of these becomes true during the move, the app stops it (STOP). On arrival: STOP, vibration, "Reached N mm", and the card resets (target cleared). CANCEL or a stop for another reason keeps the target. Moving the slider during the move retargets.
  - IR top sensor (`live.top`) shown under the height bar: amber "IR TOP" when active, grey "IR clear".
  - Obstacle (`live.obs`): LOWER and downward GO disabled ("Object under the load"); a held LOWER / downward GO is released with STOP; red banner + vibration (after ESTOP / JAM / OVERLOAD in priority). "Under the load" card shows the ultrasonic distance and CLEAR / OBJECT BELOW.
  - Gauge: green < 90 % of max, amber 90–100 %, red over max or OVERLOAD. Scale 0–2 kg.
  - Alerts (red banner + vibration): OVERLOAD, JAM, ESTOP, crane offline.
  - Not-fitted sensors (`fittedSensorsProvider` from `crane/status.sensors`): height bar "n/a" (no marker), IR "n/a", ultrasonic card "not fitted"; no `motor` -> LIFT / LOWER / GO disabled "Motor not connected"; no height -> GO disabled "No height sensor". `CraneLive.heightMm` / `amps` are nullable (`amps` is parsed but not shown).

## Mechanical key values (from the planning chats, 14-24 Nov 2026)
- Structure: 7 mm MDF, laser-cut finger-jointed box beams (68 pieces) + PETG 3D-printed parts. 740 × 300 × 618 mm overall, outreach ≈ 409 mm, hook travel 0-346 mm.
- Rated load 1.5 kg (proof 1.9 kg).
- Hoist: 25GA370 12 V 45:1 (see Open items), Ø10 printed drum on the Ø4 D-shaft, Ø7 journal in the outboard support (Ø7.4 hole, plain bearing), braided PE 0.6 mm rope, 5 dead turns.
  **Proposed v2 (22-12-2026, `mechanical/hoist-drive-v2.md`, not built):** rope on an Ø8 stainless shaft in 2 × KP08, GT2 belt 16T (motor, 4 mm bore) → 20T (8 mm), 160 mm belt, 1.25 : 1, motor in a metal 25 mm bracket on a printed hoist base; 22.9 pulses/mm (set `PULSES_PER_MM` only once fitted); tip wheel on a 624ZZ. Drum shaft 28 mm higher than v1 so the motor clears the crane base (plate is only 90 tall). Plan: build v1 as printed first (option A, 0 EGP); v2 only if the bench test needs it. Options in 3D: `mechanical/design/hoist-drive-options.html`. Option C (22-12-2026): **chosen by the team**: 688ZZ (8 × 16 × 5, 20 EGP) in support 08C + drum 07C (D-hole for the GA25-370 shaft, rope knot pocket, 5 mm longer for a **cord up to 1 mm**: then set `PULSES_PER_MM` ≈ 14.3 once fitted), print fit test 09C first; files and steps in `mechanical/stl/README-option-C.md`, generated and clearance-checked by `mechanical/stl/source/make_option_c.py` (CadQuery). Not printed yet.
- Pulley: printed Ø24 wheel (6.0 mm thick, flat faces) on a fixed Ø7 × 7.5 sleeve over a threaded M4 × 30, 2 spacer rings; U-bracket via 2 × M3 × 65 through the arm block stack.
- Load cell on two identical printed Z-parts (48 × 14 × 30), each end bolted to its own part only (M4 × 40 through-bolts), pins and bar centre on one vertical line.
- Checks: arm SF ≈ 37, deflection 0.46 mm, rope SF ≈ 14, Z-part SF ≈ 8, tipping SF ≈ 2.0 (estimated masses).
- Load cell conditioning: AD620AN RG 180 Ω (G ≈ 275); REF 1.56 V from 2.2 kΩ / 1 kΩ + LM358 follower; 16 kΩ + 1 µF film (≈ 10 Hz); 100 nF at AD620 pins 7-4.

## Running
```
mosquitto -c tools/mosquitto.conf -v           # repo root (installed on the laptop with `scoop install mosquitto`)
python tools/crane_sim.py [--host IP]          # pip install paho-mqtt; keys 0-9 load, j jam, u object under basket, e estop, l local/remote, q quit
cd app && flutter run                          # Android phone: pair the HC-05 first, then Connect → Crane → pick it
                                               # simulator: Connect → Simulator, laptop IP (same Wi-Fi)
cd app && flutter analyze && flutter test
cd app && CRANE_SIM=1 flutter test test/live   # with broker + sim running
g++ -std=c++17 -Wall -Wextra -I firmware/uno/crane_uno_m2 firmware/test/link_test.cpp -o link_test && ./link_test
python tools/wokwi/make_project.py             # then upload tools/wokwi/project/* to wokwi.com (tools/wokwi/README.md)
# compile without the IDE (its bundled arduino-cli): compile --fqbn arduino:avr:uno firmware/uno/crane_uno_m2
#                                                    (needs `lib install AltSoftSerial` once)
#                                                    compile --fqbn esp8266:esp8266:nodemcuv2 firmware/nodemcu/crane_nodemcu
```

## Docs
- `docs/exp/`: one file per wiring, how and why each connection is made: `01-overview-power-and-pins.md` (full pin map of the finished crane, 12 V / 5 V power, current budget, logic levels, what is still needed), `02-hc05-bluetooth.md`, `03-ir-top-sensor.md`, `04-load-cell-ad620.md` (AD620 gain, LM358 REF 1.56 V, RC filter), `05-motor-l298n-encoder.md` (L298N, encoder, top limit switch in IN1, jam from the encoder), `06-ultrasonic-hcsr04.md`, `07-control-panel.md` (LCD + spare HW-061 (PCF8574T) in the lid on I2C, STOP NC, E-stop in the 12 V motor line + sense divider, MODE key). `08-online-wiring-assignments.md`: the wiring split into 4 online-tool diagrams (Cirkit Designer), one per member, plus the merged full-crane diagram; PNGs go to `docs/wiring diagrams/online/`. `09-pcb-layout-nano.md`: controller board layout (Arduino Nano carrier, 120 × 90 mm = the 110 × 80 bottom-plate hole pattern + 5 mm, one existing hole in each corner; drops flat through the 180 × 100 control-panel opening of the glued base; no silkscreen text: parts numbered in the picture + legend table; motor wires straight to the L298N; 4 zones like the team's reference photo, modules plug in; placement only, not routed; since 22-12-2026 12V IN, E-STOP and MOTOR 12V are on the right (mast) edge, with a 75 × 110 × 40 mm battery space beside the board, battery 12 V 2000 mAh (chemistry not given); schematic done 22-12-2026 with D1 1N5822 reverse protection and R14 10 k ENA pull-down added, ERC clean in KiCad 10; board placed + routed the same day, DRC 0 errors; real pin orders in the first table of 09, + / − at J1 are the other way round than in the planning picture; Gerbers + drill in `crane_controller-gerbers.zip` from source/make_gerbers.py, `board-drawing.pdf` = parts + traces + dimensions from source/make_drawing.py, `tracks-1to1.pdf` = black copper at real size (source/make_tracks.py) for the workshop, which must offer plated holes; **the 2-layer board is the one to order (team, 22-12-2026)**, J14 top limit moved to the right edge, GND as tracks instead of copper fill (the filled version is kept in `old_gnd_copper/`); **but the board the team really has is the one-sided one, etched mirrored: build it only from `one_side/mirrored-board.pdf`** (11 pages: side A = copper as in `one_side/board-photo.jpg`, side B = no copper = side A flipped top to bottom; drill / cut, soldering steps 1-5, fixing, cables, tests, parts; source/make_one_side_mirrored.py; Nano upside down, U1 / U2 on the copper side, LM2596 by wires); **one-sided version** (GND tracks, 23 wire jumpers, no plated holes) in `hardware/crane_controller/one_side/`: `copper-side.pdf` for the workshop, `parts-and-jumpers.pdf` for soldering (inner connectors sit elsewhere than in 09), from source/make_board_1side.py + make_one_side_pdfs.py; parts not yet measured against print-1to1.pdf, not ordered) + how to upload in the lab (panel-mount USB extension in the back-rib USB hole, Nano Old Bootloader, E-stop pressed while uploading); pictures `pcb-layout-nano.png`, `pcb-layout-nano-labelled.png` (the earlier 168 × 90 board with all labels printed) and `pcb-fit-base-box.png` (top view + section with clearances) from `source/make_pcb_layout.py`. Diagrams in `docs/wiring diagrams/` (SVG + PNG generated by `source/make_diagrams.py`, `make_motor_power.py` and `make_pngs.py`; PNGs rendered with headless Edge / Chrome): `full-crane-wiring.png` (whole crane), `ir_top_sensor_wiring.png`, `ultrasonic_hcsr04_wiring.png`, `control_panel_wiring.png`, `motor-power-L298N-wiring.png`, `load-cell-AD620-wiring.png`, `hc05_arduino_wiring.png`.
- `firmware/uno/crane_uno_m2/README.md`: what each firmware file does, data flow, how to add a part.
- `docs/exp/app-design.md`: short summary of the app (screens, rules, how it talks to the Uno over the HC-05 with examples, code structure). Keep it in step with this file.
- `docs/hardware-bringup.md` (not written yet): wiring Uno <-> HC-05, pairing, upload, what the app should show, troubleshooting.
- `docs/crane-system-guide.md` (not written yet): one-document overview for the team: current status, app design, data flow app <-> HC-05 <-> Uno (with worked examples), wiring, and the full step-by-step to see weight + IR in the app (pairing, uploads, checks, calibration, troubleshooting). Update its status table when milestones change.
- From the planning chats: `docs/crane-load-design-spec.md` (load / structure design and checks), `docs/M1-end-to-end-steps.md` (Milestone 1 test, NodeMCU era), `docs/crane-app-code-session-brief.md` (original app brief, NodeMCU era; the app now follows this file), `docs/reports-and-links.md` (online reports and models). Print instructions in `mechanical/stl/README*.md` + `PRINT-NOTES.txt`.

## Conventions
- Clean code, clean architecture: small widgets, no business logic in widgets, repositories behind interfaces.
- A doc comment (`///` Dart, docstring Python, Doxygen C++) before every function and class: what it does, params, return.
- Line length 120 (`dart format -l 120 lib test`).
- Layout must never overflow: anything in a fixed-size box (hold / STOP / GO buttons, IR badge, top bar) uses `FittedBox(fit: BoxFit.scaleDown)`; text in rows uses `Expanded` + ellipsis. `test/dashboard_states_test.dart` renders every crane state at 320 / 360 / 393 px wide and with a 130 % font; add new states / widgets there.
- Uncaught async errors are logged (`PlatformDispatcher.onError` in `main.dart`); MQTT stream errors are handled in `MqttService`.
- Firmware: no `delay()` in loops; timing with `millis()`.
- Update this file and `history/YYYY-MM/DD-MM-YYYY.md` after any significant work.

## Key decisions
- The crane reports its fitted sensors (`crane/status.sensors`) so the same app works with the partly built crane, the full crane and the simulator; missing readings are null, never fake zeros.
- The serial protocol code lives in one plain C++ header (no Arduino dependency) so it is unit-tested on the laptop; the app's `CraneLinkCodec` (formerly the NodeMCU) validates every field (numbers / upper-case words only) before building JSON.
- Safety stays on the Uno; the app is a requester. Availability rules only avoid pointless requests.
- STOP fires on finger-down (not release) and is enabled whenever the link (Bluetooth or broker) is up, even when the crane looks offline.
- App background = any lifecycle state other than `resumed` (inactive, hidden, paused) → STOP. Safer than waiting for `paused`.
- No STOP is sent after a connection drop (impossible); the crane's 600 ms / 2 s timeouts cover it, and the hold does not resume after reconnect.
- Initial connect failures show an error; only a link that was up auto-reconnects with back-off.
- Freshness is measured from the connection time until the first sample, so "Crane offline" shows 3 s after connecting to a broker with no crane.
- `tools/` (simulator + its Mosquitto config) lives at the repo root; the Flutter project stays in `app/`. The old duplicate `broker/` folder was removed (22-11-2026).
- Go to height was first hold-to-run, then changed to tap-once at the team's request (16-11-2026). The finger dead-man is replaced by an app dead-man: the app sends the GOTO repeats itself, so if the phone freezes, loses Wi-Fi or the app goes to background, the repeats stop and the crane halts within 600 ms. The Uno still stops at the target (encoder at 50 ms is far more precise than 5 Hz telemetry) and still enforces every safety rule. No contract change was needed.

- Link to the phone: HC-05 Bluetooth instead of the NodeMCU (team decision 21-11-2026): no broker, laptop or hotspot needed for the demo; the Uno sketch did not change (same pins, same lines). The app keeps the MQTT contract internally and translates the lines itself, so telemetry / control / events and their tests did not change, and the MQTT path stays for the simulator. Cost: Android only, one phone at a time, ~10 m range.
- Milestone 1 prototypes: IR (ON/OFF) and load cell with the team's AD620 conditioning (HX711 not allowed by the course).
- AD620 REF kept at 2.2 kΩ (1.56 V) as built; 2.0 kΩ (1.67 V) would sit inside the AD620's 1.6 V REF minimum: recommended, not yet done.
- No ball bearings: printed pulley wheel on a fixed sleeve; drum journal in a printed support.
- 25GA370 spur gearmotor instead of the worm motor (availability).
- Pin map follows the team's Simscuit "Smart Crane" design (20-12-2026) instead of the earlier plan (encoder D2/D3, IN1 D7, IN2 D10, ACS712 A1, load cell A0). Kept from it: L298N on D2/D3/D5, encoder D7/D10, panel pins (its ACS712 on A0 was dropped 22-12-2026). The existing parts moved to the free pins (load cell A1, IR A2, HC-05 D8/D9). The encoder loses the external interrupts but is counted with pin-change interrupts.

## Open items
- Firmware m2 covers the load cell + IR, and since 20-12-2026 the motor (`HAS_MOTOR 1`: LIFT / LOWER hold-to-run with the 600 ms / 2 s timeouts, soft start, brake, stop on OVERLOAD / top) and the encoder (`HAS_ENCODER 1` since it counted on the bench: `h`, GOTO, JAM when driven but not counting, top at 346 mm, soft bottom limit 5 mm like the simulator). Height starts at 0 at power-up = hook on the table (no homing yet). Ultrasonic `us` / `obs` added the same day (`HAS_ULTRASONIC 1`; without the encoder the obstacle rule falls back to `us < 100 mm`). Still to do: E-stop sense, panel key (LOCAL). Motor code not yet run on the real motor; the first bench run counted 0 encoder pulses (motor turning not confirmed).
- Bench motor wiring (20-12-2026) is without the E-stop (panel, later) and the top limit switch (D3 straight to IN1). No ACS712 on the crane (team decision 22-12-2026): jam is detected from the encoder. The team's L298N has an ENA pin (confirmed 22-12-2026): jumper off, D5 → ENA, 10 kΩ ENA → GND (R14), `MOTOR_HAS_ENA 1`.
- Pin map for the full crane (docs/exp/01), from the team's Simscuit design "Smart Crane" (20-12-2026): D2 IN2, D3 IN1 (via top limit switch NC + 10 k pull-down), D4 Trig / D11 Echo (HC-SR04), D5 ENA (PWM; the Simscuit file has ENA on D2 / IN2 on D5, swapped because D2 has no PWM), D6 buzzer, D7 / D10 encoder A / B (4.7 k pull-ups, count with pin-change interrupts, not polling), D8/D9 HC-05 on **AltSoftSerial**, D12 STOP (NC), D13 LED, A0 spare (no current sensor), A1 load cell, A2 IR, A3 E-stop sense (10 k / 4.7 k), A4/A5 I2C (LCD 0x27, HW-061 / PCF8574T 0x20 in the panel lid: P0 LIFT, P1 LOWER, P2 RESET, P4 MODE, P5 green, P6 amber, P7 red, P3 unusable). A0 is the only free pin. The m2 firmware already uses A1 / A2 / D8-D9; **the bench board still has to be rewired** (load cell A0 → A1, IR D2 → A2, HC-05 D10/D11 → D8/D9).
- Simscuit design file errors to fix when building: LM2596 set to 5 V into VIN (use 7.5 V), ACS712 in the motor lead (leave it out: OUT1 straight to M1; 100 nF across M1–M2), no MODE switch and old expander pins (since 22-12-2026: MODE P4, green P5, amber P6, red P7).
- Motor: **25GA370 12 V, 45:1 (≈130 rpm) with built-in Hall encoder**, as in the current mechanical design `mechanical/design/crane-structure-3d.html` (15-11-2026; `mechanical/README.md`, `bom.csv` and STEP still show the old JGY-370 / Ø30 drum). Drive: motor held by its face in printed bracket 06, drum 07 (core Ø10, 100 % PETG) on the Ø4 D-shaft, its Ø7 journal in outboard support 08; rope Ø0.6 in one layer, ≈33 mm per turn, single pulley at the arm tip. ≈1.9 kg·cm rated vs ≈1.15 needed (SF ≈1.65), ≈50 mm/s, stall ≈1.2 A (under the L298N's 2 A; jam threshold ≈0.8 A, measure). Encoder: 495 pulses per drum turn on A rising (≈15/mm), ≈1 kHz while moving. 45:1 spur gearbox is back-drivable: expect the load to sink unpowered; brake (IN1 = IN2 = LOW) and hold with the encoder when stopped.
- First Bluetooth connection phone <-> HC-05 <-> Uno worked on 21-11-2026 (vivo V2570). Still to check: live weight / IR / TARE / overload over Bluetooth, reconnect after walking out of range.
- If an iPhone is ever required: swap the HC-05 for an HM-10 (BLE) and add a BLE `BluetoothPort`; the gateway and codec stay.
