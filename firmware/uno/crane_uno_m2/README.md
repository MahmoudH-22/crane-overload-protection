# crane_uno_m2: Arduino Uno firmware (milestone 2)

The Uno reads the sensors, makes **every safety decision** (overload, top of travel, what the app may do) and talks to the phone app through the HC-05. The app only shows data and sends requests the Uno may refuse.

Open `crane_uno_m2.ino` in Arduino IDE: every file below opens as a tab and is compiled together. Board: **Arduino Uno**.

---

## What each file is for

| File | What's in it |
|---|---|
| `crane_uno_m2.ino` | only `setup()` and the loop schedule (which part runs when) |
| `config.h` | **the one place to change things:** `HAS_*` flags (which parts are fitted), pins, limits, timing |
| `ir_sensor.h/.cpp` | IR top sensor (A2, 20 ms debounce, LED 13 mirrors it) |
| `load_cell.h/.cpp` | load cell + AD620 on A1: oversampling, filter, EEPROM calibration (tare, calibrate, clear) |
| `crane_state.h/.cpp` | crane state (weight, max, overload, top, jam), overload latch every 50 ms, TOP event, `atTop()`, `heightMm()` |
| `commands.h/.cpp` | app commands and their rules: LIFT / LOWER (refused JAM, OVERLOAD / TOP going up, BUSY the other way), GOTO (needs the encoder, 5–346 mm), STOP, RESET (< 95 % of max, also clears JAM), TARE (only IDLE), SET_MAX (0.5–1.5 kg); `NOT_FITTED` without the motor / encoder |
| `motor.h/.cpp` | L298N hoist motor (`HAS_MOTOR`): soft start, brake when stopped, stops by itself: no repeat for 600 ms, no app message for 2 s (`LINK_LOST`), OVERLOAD or top while lifting, GOTO arrival, encoder not counting (`JAM`). `MOTOR_HAS_ENA 0` = module without ENA pin (PWM on IN1 D3 / IN2 D5) |
| `ultrasonic.h/.cpp` | HC-SR04 under the basket (`HAS_ULTRASONIC`, Trig D4 / Echo D11): trigger every 60 ms, echo timed by a pin-change interrupt (never waits). Obstacle: with the encoder `us < h − 30` (or no echo) at `h ≥ 50`; without it `us < 100 mm`. Set after 2 readings, clears after 0.5 s; LOWER refused `OBSTACLE`, a lowering stops |
| `encoder.h/.cpp` | motor Hall encoder (`HAS_ENCODER`): pin-change interrupt on D7, B on D10 gives the direction, ≈ 15 pulses / mm; height starts at 0 at power-up (hook on the table); LOWER does nothing / stops at 5 mm (soft bottom limit, as in the simulator) |
| `app_link.h/.cpp` | HC-05 link (AltSoftSerial D8 / D9, 9600; library "AltSoftSerial"): sends L / A / E / S lines, reads C lines and passes them to `commands` |
| `usb_console.h/.cpp` | Serial Monitor commands (`t`, `c`, `s`, `x`, `p`) and the status line every 0.5 s |
| `crane_link.h` | the line format + checksum (shared with the old NodeMCU sketch; the app has a Dart copy, `crane_link_codec.dart`) |

Each `.h` says **what** a part offers (with a comment on every function); its `.cpp` says **how**. Other files only include the `.h`.

---

## How the parts work together

```
               every loop pass                 every 50 ms           every 200 ms / 2 s
 ir_sensor ──► crane_state.updateTop()    crane_state.safetyTick()   app_link.sendLive() / sendSensors()
 load_cell ──► update() (filter)     ───► weight, overload latch ───►  L line / S line ──► HC-05 ──► app
                                                    ▲
 app ──► HC-05 ──► app_link.poll() ──► commands.handle() ── RESET / TARE / SET_MAX ──► A ack + E event lines
 USB ──► usb_console.poll() (t c s x p)        every 0.5 s: usb_console.printStatus()
```

Nothing waits (`delay`) in the loop, so a command from the app is handled within a few milliseconds. Only the USB calibration commands `t` and `c` block for 1.5–2 s on purpose (averaging for an accurate zero / slope).

---

## Lines sent to and received from the app (`crane_link.h`)

| Line | Direction | Example | Meaning |
|---|---|---|---|
| `L` | Uno → app, 200 ms | `L,123456,0.512,1.50,,,0,IDLE,REMOTE,NONE,,0*3C` | live: time, kg, max, height, current, top, state, mode, source, ultrasonic, obstacle (empty = not fitted) |
| `S` | Uno → app, 2 s | `S,kg top` | fitted sensors (from the `HAS_*` flags) |
| `E` | Uno → app | `E,1001,TARE,0.000` | event: OVERLOAD, OVERLOAD_CLEARED, TOP, JAM, LINK_LOST, OBSTACLE, OBSTACLE_CLEARED, RESET, TARE, MAX_CHANGED |
| `A` | Uno → app | `A,42,0,BUSY` | reply to a command: ok 1/0 + reason |
| `C` | app → Uno | `C,42,TARE` / `C,7,SET_MAX,1.200` / `C,9,LIFT` (every 250 ms while held) | command (PING every 1 s keeps the link alive) |

`*XX` at the end = XOR checksum in hex; a line with a wrong checksum is dropped.

---

## Serial Monitor (115200 baud, line ending "Newline")

| Type | Does |
|---|---|
| `t` | tare: zero with the basket empty (saved) |
| `c 1000` | calibrate with a known weight in grams (saved) |
| `s` | show the calibration and the cell sensitivity (mV/V) |
| `x` | clear the calibration |
| `p` | status line on / off |

Status line: `kg 0.512  max 1.50  IR clear  st LIFTING  pwm 200  h 120.4  us 312 clear  link ok/bad 125/0  app yes` (`h` only with the encoder). Moves print `MOVE up`, `STOP: <why>`, `REFUSED LIFT TOP`.

## Testing the motor from the app
1. Bench-test the wiring first with `firmware/uno/tests/motor_encoder_test` (the motor turns both ways; the encoder counts).
2. `config.h`: `HAS_MOTOR 1`; `HAS_ENCODER 1` only if the encoder counted (otherwise every move stops as `JAM` after 0.5 s); `MOTOR_HAS_ENA` to match the L298N.
3. Upload, connect the app: the S line now has `motor`, so LIFT / LOWER are enabled (GO too with `h`). Hold LIFT: the motor runs while held and stops ≤ 0.6 s after release.
4. LIFT is refused while the IR sees something (`TOP`): keep the IR sensor clear on the bench.

---

## Adding the next part (current, E-stop sense, panel)

1. Add a pair `motor.h` / `motor.cpp` (or `encoder.*`, …) with a `begin()` and an `update()`, like `ir_sensor.*`.
2. Put its pins in `config.h` and set its flag (`HAS_MOTOR 1`).
3. Call it from `setup()` / `loop()` in `crane_uno_m2.ino`.
4. Put its safety rules in `crane_state.cpp` (automatic stops) or `commands.cpp` (accept / refuse commands).
5. Fill its field in `app_link.cpp` `sendLive()`. `sendSensors()` already reports it from the flag, and the app enables the matching card / buttons by itself.

---

## Related
- Wiring and why each connection is made: `docs/exp/` (`01-overview-power-and-pins.md`, `02-hc05-bluetooth.md`, `03-ir-top-sensor.md`, `04-load-cell-ad620.md`).
- HC-05 not found / no answer: `firmware/uno/hc05_setup/`.
- Full message contract: `CLAUDE.md`.
