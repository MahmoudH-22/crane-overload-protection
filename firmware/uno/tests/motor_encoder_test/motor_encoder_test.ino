/**
 * @file motor_encoder_test.ino
 * @brief Bench test for the hoist motor: L298N + GA25-370 Hall encoder (+ optional ACS712), driven from the
 *        Serial Monitor (115200 baud, "No line ending" or "Newline" both work).
 *
 * Wiring (docs/exp/05-motor-l298n-encoder.md, docs/wiring diagrams/motor-power-L298N-wiring.png):
 *   D5 -> ENA (jumper removed)   D3 -> IN1 (direct, or via the top limit switch COM-NC + 10 k pull-down)
 *   D2 -> IN2                    D7 <- encoder A (4.7 k pull-up)   D10 <- encoder B (4.7 k pull-up)
 *   A0 <- ACS712 OUT (only if HAS_CURRENT 1)
 *   12 V adapter -> fuse -> switch -> L298N +12V (the E-stop goes in this wire later).
 *   L298N GND = adapter minus = Uno GND (one star point).
 *
 * If the L298N has no usable ENA pin, set HAS_ENA 0 and wire: D3 -> IN1, D5 -> IN2 (D2 unused).
 *
 * Keys:
 *   u = lift, d = lower, s = stop (brake), 1..9 = speed (10 %..100 %), t = lift exactly one drum turn,
 *   z = zero the count, x = encoder stall stop on / off, h = help.
 * The status line also shows the raw A / B levels and how many times each changed (wiring diagnostics).
 * Safety for the bench: every move stops by itself after RUN_LIMIT_MS, and stops at once if the encoder
 * does not move while the motor is driven (stall, speed too low, or encoder not wired). Rope off the drum!
 */

#define HAS_ENA 1      ///< 1 = speed PWM on ENA (D5); 0 = no ENA pin: PWM on IN1 (D3) / IN2 (D5)
#define HAS_CURRENT 0  ///< 1 = ACS712-5A fitted on A0

const uint8_t PIN_IN1 = 3;  ///< L298N IN1 (LIFT); Timer2 PWM, used when HAS_ENA is 0
#if HAS_ENA
const uint8_t PIN_ENA = 5;  ///< L298N ENA, speed PWM (Timer0, ~980 Hz)
const uint8_t PIN_IN2 = 2;  ///< L298N IN2 (LOWER)
#else
const uint8_t PIN_IN2 = 5;  ///< L298N IN2 (LOWER) with PWM, because ENA is tied to 5 V on the module
#endif
const uint8_t PIN_ENC_A = 7;   ///< encoder A, PD7 = PCINT23
const uint8_t PIN_ENC_B = 10;  ///< encoder B, PB2 (read only, no interrupt)
const uint8_t PIN_CURRENT = A0;

const int8_t ENC_SIGN = +1;             ///< set to -1 if the count goes DOWN while lifting
const long PULSES_PER_DRUM_TURN = 495;  ///< 11 per motor turn x 45 (A rising edges)
const float PULSES_PER_MM = 15.0f;      ///< 495 pulses per 33 mm of rope
const unsigned long RUN_LIMIT_MS = 3000;     ///< a u / d move stops by itself after this
const unsigned long STALL_START_MS = 400;    ///< time allowed to start turning
const unsigned long STALL_WINDOW_MS = 300;   ///< must move at least STALL_MIN_PULSES in each window
const long STALL_MIN_PULSES = 5;
const float ACS_V_PER_A = 0.185f;  ///< ACS712-5A sensitivity

enum class Motion : uint8_t { STOPPED, LIFTING, LOWERING };

volatile long encPulses = 0;  ///< A rising edges, +1 lifting / -1 lowering (x ENC_SIGN)
volatile uint8_t lastA = 0;
volatile uint16_t edgesA = 0;  ///< every change of A (diagnostics: does A toggle at all?)
volatile uint16_t edgesB = 0;  ///< every change of B
bool stallCheck = true;        ///< x key turns the encoder stall stop off (to test the motor alone)

Motion motion = Motion::STOPPED;
uint8_t speedPwm = 150;          ///< 0..255, default ~60 %
unsigned long moveStartMs = 0;
unsigned long runLimitMs = RUN_LIMIT_MS;
long turnTarget = 0;             ///< t key: stop when the count reaches this (0 = not used)
unsigned long stallWindowMs = 0;
long stallWindowPulses = 0;
unsigned long lastPrintMs = 0;
long lastPrintPulses = 0;
int acsZero = 512;               ///< ADC value at 0 A, measured at start-up
float acsFiltered = 512.0f;      ///< low-pass of the ADC value (PWM ripple averaged out)

/**
 * @brief Pin-change interrupt for port D (D0..D7): only D7 (encoder A) is enabled in PCMSK2.
 *        On a rising edge of A, B tells the direction (LOW = one way, HIGH = the other).
 */
ISR(PCINT2_vect) {
  uint8_t a = (PIND >> 7) & 1;
  if (a != lastA) edgesA++;
  if (a && !lastA) {
    bool b = (PINB >> 2) & 1;
    encPulses += b ? -ENC_SIGN : ENC_SIGN;
  }
  lastA = a;
}

/** @brief Pin-change interrupt for port B: only D10 (encoder B) is enabled in PCMSK0; counts its changes. */
ISR(PCINT0_vect) { edgesB++; }

/**
 * @brief Reads the encoder count safely (a long is 4 bytes; the ISR could change it mid-read).
 * @return pulses since start or since the last z
 */
long readPulses() {
  noInterrupts();
  long p = encPulses;
  interrupts();
  return p;
}

/**
 * @brief Sets the L298N pins for a motion at the current speed. STOPPED = brake (both IN LOW, motor shorted).
 * @param m the motion to drive
 */
void drive(Motion m) {
#if HAS_ENA
  digitalWrite(PIN_IN1, m == Motion::LIFTING ? HIGH : LOW);
  digitalWrite(PIN_IN2, m == Motion::LOWERING ? HIGH : LOW);
  analogWrite(PIN_ENA, m == Motion::STOPPED ? 255 : speedPwm);  // 255 + both LOW = brake
#else
  analogWrite(PIN_IN1, m == Motion::LIFTING ? speedPwm : 0);
  analogWrite(PIN_IN2, m == Motion::LOWERING ? speedPwm : 0);
#endif
}

/**
 * @brief Starts a move and arms the run limit and the stall check.
 * @param m LIFTING or LOWERING
 * @param limitMs the move stops by itself after this many ms
 */
void startMove(Motion m, unsigned long limitMs) {
  motion = m;
  moveStartMs = millis();
  runLimitMs = limitMs;
  stallWindowMs = moveStartMs + STALL_START_MS;
  stallWindowPulses = readPulses();
  drive(m);
}

/**
 * @brief Brakes the motor and prints why.
 * @param why short reason shown in the Serial Monitor
 */
void stopMove(const __FlashStringHelper *why) {
  motion = Motion::STOPPED;
  turnTarget = 0;
  drive(Motion::STOPPED);
  Serial.print(F(">> STOP: "));
  Serial.println(why);
}

/** @brief Prints the key list. */
void printHelp() {
  Serial.println(F("u lift | d lower | s stop | 1..9 speed | t one drum turn up | z zero | x stall stop on/off | h help"));
  Serial.println(F("Each move stops by itself after 3 s, or at once if the encoder does not move."));
}

/**
 * @brief Prints one status line: motion, speed, count, rope mm, pulse rate and (if fitted) current.
 * @param now millis() of this loop
 */
void printStatus(unsigned long now) {
  long p = readPulses();
  float rate = (p - lastPrintPulses) * 1000.0f / (now - lastPrintMs);
  lastPrintPulses = p;
  lastPrintMs = now;
  Serial.print(motion == Motion::LIFTING ? F("LIFT ") : motion == Motion::LOWERING ? F("LOWER") : F("STOP "));
  Serial.print(F("  pwm "));
  Serial.print(speedPwm);
  Serial.print(F("  pulses "));
  Serial.print(p);
  Serial.print(F("  rope "));
  Serial.print(p / PULSES_PER_MM, 1);
  Serial.print(F(" mm  rate "));
  Serial.print(rate, 0);
  Serial.print(F(" /s"));
  noInterrupts();
  uint16_t ea = edgesA, eb = edgesB;
  interrupts();
  Serial.print(F("  | A="));
  Serial.print(digitalRead(PIN_ENC_A));
  Serial.print(F(" B="));
  Serial.print(digitalRead(PIN_ENC_B));
  Serial.print(F(" edges A "));
  Serial.print(ea);
  Serial.print(F(" B "));
  Serial.print(eb);
#if HAS_CURRENT
  Serial.print(F("  A0 "));
  Serial.print(acsFiltered * 5.0f / 1023.0f, 3);
  Serial.print(F(" V  I "));
  Serial.print((acsFiltered - acsZero) * 5.0f / 1023.0f / ACS_V_PER_A, 2);
  Serial.print(F(" A"));
#endif
  Serial.println();
}

/**
 * @brief Handles one Serial Monitor key.
 * @param c the key
 */
void handleKey(char c) {
  if (c >= '1' && c <= '9') {
    speedPwm = (uint8_t)((c - '0') * 255 / 9);
    if (motion != Motion::STOPPED) drive(motion);
    Serial.print(F("speed pwm "));
    Serial.println(speedPwm);
    return;
  }
  switch (c) {
    case 'u': startMove(Motion::LIFTING, RUN_LIMIT_MS); break;
    case 'd': startMove(Motion::LOWERING, RUN_LIMIT_MS); break;
    case 's': stopMove(F("key s")); break;
    case 't':
      turnTarget = readPulses() + PULSES_PER_DRUM_TURN;
      startMove(Motion::LIFTING, 10000);
      Serial.println(F("lifting one drum turn (495 pulses): mark the drum and check it turns once"));
      break;
    case 'z':
      noInterrupts();
      encPulses = 0;
      interrupts();
      lastPrintPulses = 0;
      Serial.println(F("count zeroed"));
      break;
    case 'x':
      stallCheck = !stallCheck;
      Serial.println(stallCheck ? F("encoder stall stop ON") : F("encoder stall stop OFF (3 s run limit still on)"));
      break;
    case 'h': printHelp(); break;
    default: break;  // newline, carriage return, other keys
  }
}

/**
 * @brief Stops the move on run limit, one-turn target or encoder stall. Called every loop while moving.
 * @param now millis() of this loop
 */
void checkMove(unsigned long now) {
  if (motion == Motion::STOPPED) return;
  long p = readPulses();
  if (turnTarget != 0 && p >= turnTarget) {
    stopMove(F("one drum turn done (if the count went DOWN instead, set ENC_SIGN -1)"));
    return;
  }
  if (now - moveStartMs >= runLimitMs) {
    stopMove(F("run limit"));
    return;
  }
  if (stallCheck && (long)(now - stallWindowMs) >= 0) {
    if (labs(p - stallWindowPulses) < STALL_MIN_PULSES) {
      stopMove(F("encoder not moving (stall, speed too low, or encoder not wired)"));
      return;
    }
    stallWindowPulses = p;
    stallWindowMs = now + STALL_WINDOW_MS;
  }
}

/** @brief Sets the pins, enables the encoder interrupt, measures the ACS712 zero and prints the help. */
void setup() {
  Serial.begin(115200);
  pinMode(PIN_IN1, OUTPUT);
  pinMode(PIN_IN2, OUTPUT);
#if HAS_ENA
  pinMode(PIN_ENA, OUTPUT);
#endif
  drive(Motion::STOPPED);

  pinMode(PIN_ENC_A, INPUT_PULLUP);  // the external 4.7 k pull-ups do the real work
  pinMode(PIN_ENC_B, INPUT_PULLUP);
  lastA = digitalRead(PIN_ENC_A);
  PCMSK2 |= bit(PCINT23);  // D7
  PCICR |= bit(PCIE2);
  PCMSK0 |= bit(PCINT2);  // D10 (edge counter only)
  PCICR |= bit(PCIE0);

#if HAS_CURRENT
  long sum = 0;
  for (uint8_t i = 0; i < 64; i++) sum += analogRead(PIN_CURRENT);  // motor is stopped: this is 0 A
  acsZero = sum / 64;
  acsFiltered = acsZero;
  Serial.print(F("ACS712 zero: "));
  Serial.print(acsZero * 5.0f / 1023.0f, 3);
  Serial.println(F(" V (expect about 2.50)"));
#endif
  Serial.println(F("Motor + encoder bench test"));
  printHelp();
  lastPrintMs = millis();
}

/** @brief Reads keys, filters the current, checks the move and prints status (250 ms moving, 1 s stopped). */
void loop() {
  unsigned long now = millis();
  while (Serial.available()) handleKey((char)Serial.read());
#if HAS_CURRENT
  acsFiltered += (analogRead(PIN_CURRENT) - acsFiltered) * 0.05f;
#endif
  checkMove(now);
  unsigned long period = motion == Motion::STOPPED ? 1000 : 250;
  if (now - lastPrintMs >= period) printStatus(now);
}
