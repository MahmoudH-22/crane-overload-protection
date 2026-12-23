/**
 * @file config.h
 * @brief Crane Uno m2: everything you may need to change in one place: which parts are fitted, pins, limits, timing.
 *
 * Set a HAS_* flag to 1 when that part is wired and tested. The flags decide what the crane reports to the app
 * (the S line) and which code runs; the app enables the matching cards and buttons by itself.
 */
#pragma once
#include <Arduino.h>

// ------------------------------------------------------------------ fitted parts
#define HAS_LOAD_CELL 1 ///< load cell + AD620 on A1
#define HAS_IR 1          ///< IR top-of-travel sensor
#define HAS_MOTOR 1       ///< L298N + hoist motor: LIFT / LOWER from the app (hold-to-run)
#define HAS_CURRENT 0     ///< no current sensor on this crane (dropped 22-12-2026): a = null, jam from the encoder
#define HAS_ENCODER 1     ///< motor Hall encoder -> height h, GOTO, jam check (counts on the bench, 20-12-2026)
#define MOTOR_HAS_ENA 1   ///< 1 = speed PWM on ENA (D5, jumper removed); 0 = no ENA pin: IN1 D3 / IN2 D5 both PWM
#define HAS_ULTRASONIC 1  ///< HC-SR04 under the basket: us, obstacle (Trig D4, Echo D11)

/** Firmware tag (shown on the USB monitor). */
const char FW_TAG[] = "m2.0";

// ------------------------------------------------------------------ pins
// Full-crane pin map (Simscuit "Smart Crane" design, 20-12-2026; docs/exp/01-overview-power-and-pins.md):
//   D2 L298N IN2 (LOWER)   D3 L298N IN1 via top limit switch NC   D4 HC-SR04 Trig   D5 L298N ENA (PWM)
//   D6 buzzer   D7 encoder A   D8 / D9 HC-05 (AltSoftSerial)   D10 encoder B   D11 HC-SR04 Echo   D12 STOP (NC)
//   D13 LED   A0 spare   A1 load cell   A2 IR   A3 E-stop sense   A4 / A5 I2C (LCD 0x27, PCF8574 0x20)
/** IR module OUT (FC-51, active LOW), read as a digital input. */
const uint8_t PIN_IR = A2;
/** Built-in LED, mirrors the IR state. */
const uint8_t PIN_IR_LED = 13;
/** AD620 output (through 16 k / 1 uF). */
const uint8_t PIN_LOAD = A1;
/** L298N IN1 = LIFT (through the top limit switch NC when fitted). Timer2 PWM, used when MOTOR_HAS_ENA is 0. */
const uint8_t PIN_MOTOR_IN1 = 3;
#if MOTOR_HAS_ENA
/** L298N ENA: speed PWM (Timer0, ~980 Hz). Remove the ENA jumper. */
const uint8_t PIN_MOTOR_ENA = 5;
/** L298N IN2 = LOWER. */
const uint8_t PIN_MOTOR_IN2 = 2;
#else
/** L298N IN2 = LOWER, with PWM because ENA stays tied to 5 V on the module (D2 unused). */
const uint8_t PIN_MOTOR_IN2 = 5;
#endif
/** Encoder A (PD7 = PCINT23): counted on its rising edge by a pin-change interrupt. */
const uint8_t PIN_ENC_A = 7;
/** Encoder B (PB2): read in the interrupt to get the direction. */
const uint8_t PIN_ENC_B = 10;
/** HC-SR04 Trig: 10 us pulse starts a measurement. */
const uint8_t PIN_US_TRIG = 4;
/** HC-SR04 Echo (PB3 = PCINT3): timed by a pin-change interrupt. */
const uint8_t PIN_US_ECHO = 11;
/** HC-05 TXD -> Uno RX. Fixed by AltSoftSerial on the Uno (ICP1); listed here for the docs. */
const uint8_t PIN_BT_RX = 8;
/** Uno TX -> 1 k / 2 k divider -> HC-05 RXD. Fixed by AltSoftSerial on the Uno (OC1A). */
const uint8_t PIN_BT_TX = 9;

// ------------------------------------------------------------------ serial speeds
/** USB Serial Monitor. */
const long USB_BAUD = 115200;
/** HC-05 data-mode speed (factory default; set with firmware/uno/hc05_setup). */
const long BT_BAUD = 9600;

// ------------------------------------------------------------------ crane limits (same as tools/crane_sim.py)
/** Highest overload limit the app may set, kg (also the start value). */
const float MAX_LIMIT_KG = 1.5;
/** Lowest overload limit, kg (below -> ack RANGE). */
const float MIN_LIMIT_KG = 0.5;
/** Consecutive 50 ms readings above max before OVERLOAD latches. */
const uint8_t OVERLOAD_READINGS = 3;
/** RESET is accepted only below this fraction of max. */
const float RESET_FRACTION = 0.95;

// ------------------------------------------------------------------ hoist (same values as tools/crane_sim.py)
const float TOP_MM = 346.0;         ///< top of hook travel; LIFT refused / stopped here (with the encoder)
const float BOTTOM_MM = 5.0;        ///< soft bottom limit (encoder): LOWER does nothing / stops here
const float GOTO_MIN_MM = BOTTOM_MM; ///< lowest GOTO target (below -> RANGE)
const float GOTO_TOL_MM = 3.0;      ///< GOTO counts as arrived within this distance
const float START_HEIGHT_MM = 0.0;  ///< height assumed at power-up (hook resting on the table)
const float PULSES_PER_MM = 15.0;   ///< encoder A rising edges per mm of rope (495 per 33 mm drum turn)
const int8_t ENC_SIGN = +1;         ///< -1 if the count goes DOWN while lifting (or swap the A / B wires)
const uint8_t MOTOR_PWM_RUN = 200;  ///< LIFT / LOWER speed, 0..255
const uint8_t MOTOR_PWM_MIN = 90;   ///< lowest PWM that still turns the motor (soft start / GOTO slow-down)
const uint16_t MOTOR_RAMP_MS = 300; ///< soft start from MOTOR_PWM_MIN to the full speed
const float GOTO_PWM_PER_MM = 6.0;  ///< GOTO speed = this x distance to go, clamped to MIN..RUN
const uint16_t HOLD_TIMEOUT_MS = 600;  ///< no LIFT / LOWER / GOTO repeat within this -> stop
const uint16_t LINK_TIMEOUT_MS = 2000; ///< no message at all from the app -> stop app motion, LINK_LOST
const uint16_t JAM_START_MS = 500;     ///< encoder jam check starts this long after a move starts
const uint16_t JAM_WINDOW_MS = 300;    ///< the encoder must count at least JAM_MIN_PULSES in each window
const uint8_t JAM_MIN_PULSES = 5;

// ------------------------------------------------------------------ ultrasonic (same values as tools/crane_sim.py)
const uint16_t US_PERIOD_MS = 60;         ///< one measurement every 60 ms (HC-SR04 minimum cycle)
const uint16_t US_TIMEOUT_MS = 30;        ///< no echo within this -> "no echo"
const unsigned long US_MAX_ECHO_US = 25000; ///< longer echo (> ~4 m) = no echo
const float US_BLIND_MM = 20.0;           ///< closer than this cannot be measured -> "us": null
const float US_MARGIN_MM = 30.0;          ///< with the encoder: obstacle if us < h - this
const float US_MIN_CHECK_MM = 50.0;       ///< with the encoder: no check below this hook height (table too close)
const float US_NEAR_MM = 100.0;           ///< without the encoder: obstacle if us < this (height unknown)
const uint8_t OBSTACLE_SET_READINGS = 2;  ///< obstacle readings in a row to set
const uint16_t OBSTACLE_CLEAR_MS = 500;   ///< continuous clear time to clear (no RESET)

// ------------------------------------------------------------------ timing, ms
const uint16_t SAFETY_MS = 50;    ///< safety step (overload latch)
const uint16_t LIVE_MS = 200;     ///< live line to the app
const uint16_t SENSORS_MS = 2000; ///< fitted-sensor list to the app
const uint16_t PRINT_MS = 500;    ///< status line on USB
