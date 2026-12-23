/**
 * @file motor.cpp
 * @brief Hoist motor: see motor.h.
 */
#include "motor.h"

#include "app_link.h"
#include "config.h"
#include "crane_state.h"
#include "encoder.h"
#include "ultrasonic.h"

namespace motor {

namespace {
int8_t dir = 0;               ///< +1 lifting, -1 lowering, 0 stopped
float target = NAN;           ///< GOTO target in mm, NAN for a plain LIFT / LOWER
unsigned long startMs = 0;    ///< when the current direction started (soft start)
unsigned long lastCmdMs = 0;  ///< last accepted repeat (hold-to-run)
unsigned long jamWindowMs = 0;
long jamWindowPulses = 0;
uint8_t appliedPwm = 0;

/**
 * Sets the L298N pins.
 * @param d +1 lift, -1 lower, 0 brake.
 * @param duty Speed 0..255 (ignored for the brake).
 * @return Nothing.
 */
void drive(int8_t d, uint8_t duty) {
  appliedPwm = d ? duty : 0;
#if MOTOR_HAS_ENA
  digitalWrite(PIN_MOTOR_IN1, d > 0 ? HIGH : LOW);
  digitalWrite(PIN_MOTOR_IN2, d < 0 ? HIGH : LOW);
  analogWrite(PIN_MOTOR_ENA, d ? duty : 255);  // ENA HIGH + both IN LOW = brake
#else
  analogWrite(PIN_MOTOR_IN1, d > 0 ? duty : 0);  // both LOW = brake (ENA tied HIGH on the module)
  analogWrite(PIN_MOTOR_IN2, d < 0 ? duty : 0);
#endif
}

/**
 * Speed for this moment: soft start, then full speed, slower near a GOTO target.
 * @param now millis().
 * @return PWM duty.
 */
uint8_t speedNow(unsigned long now) {
  float full = MOTOR_PWM_RUN;
#if HAS_ENCODER
  if (!isnan(target)) full = constrain(GOTO_PWM_PER_MM * fabs(target - encoder::heightMm()), MOTOR_PWM_MIN, MOTOR_PWM_RUN);
#endif
  const float ramp = min(1.0f, (now - startMs) / (float)MOTOR_RAMP_MS);
  return (uint8_t)(MOTOR_PWM_MIN + (full - MOTOR_PWM_MIN) * ramp);
}

/**
 * Encoder jam check: driven but the encoder hardly counts in a JAM_WINDOW_MS window -> JAM latched.
 * @param now millis().
 * @return true if a jam was found (the motor is already stopped).
 */
bool jammed(unsigned long now) {
#if HAS_ENCODER
  if ((long)(now - jamWindowMs) < 0) return false;
  const long p = encoder::pulses();
  if (labs(p - jamWindowPulses) < JAM_MIN_PULSES) {
    crane::jam = true;
    stop("JAM: encoder not counting");
    link::event("JAM", crane::kg);
    return true;
  }
  jamWindowPulses = p;
  jamWindowMs = now + JAM_WINDOW_MS;
#else
  (void)now;
#endif
  return false;
}
}  // namespace

void begin() {
  pinMode(PIN_MOTOR_IN1, OUTPUT);
  pinMode(PIN_MOTOR_IN2, OUTPUT);
#if MOTOR_HAS_ENA
  pinMode(PIN_MOTOR_ENA, OUTPUT);
#endif
  drive(0, 0);
}

void run(int8_t d, float targetMm) {
  const unsigned long now = millis();
  lastCmdMs = now;
  const bool changed = d != dir || isnan(targetMm) != isnan(target) || (!isnan(targetMm) && targetMm != target);
  target = targetMm;
  if (d != dir) {
    dir = d;
    startMs = now;
    jamWindowMs = now + JAM_START_MS;
    jamWindowPulses = encoder::pulses();
  }
  if (changed) {
    Serial.print(d > 0 ? F("MOVE up") : F("MOVE down"));
    if (!isnan(target)) {
      Serial.print(F(" to "));
      Serial.print(target, 0);
      Serial.print(F(" mm"));
    }
    Serial.println();
  }
  drive(dir, speedNow(now));
}

void stop(const char* why) {
  if (dir != 0 && *why) {
    Serial.print(F("STOP: "));
    Serial.println(why);
  }
  dir = 0;
  target = NAN;
#if HAS_MOTOR
  drive(0, 0);  // without the motor the pins are left alone
#endif
}

void update() {
  if (dir == 0) return;
  const unsigned long now = millis();
  if (now - lastCmdMs > HOLD_TIMEOUT_MS) return stop("no repeat within 600 ms");
  if (now - link::lastMsgMs > LINK_TIMEOUT_MS) {
    stop("link lost");
    link::event("LINK_LOST", crane::kg);
    return;
  }
  if (dir > 0 && crane::overload) return stop("OVERLOAD");
  if (dir < 0 && ultrasonic::obstacle()) return stop("OBSTACLE under the load");  // event sent by ultrasonic
  if (dir > 0 && crane::top) return stop("IR top");
#if HAS_ENCODER
  const float h = encoder::heightMm();
  if (dir > 0 && h >= TOP_MM) {
    stop("top of travel");
    link::event("TOP", crane::kg);
    return;
  }
  if (dir < 0 && h <= BOTTOM_MM) return stop("bottom limit");
  if (!isnan(target) && ((dir > 0 && h >= target - GOTO_TOL_MM / 3) || (dir < 0 && h <= target + GOTO_TOL_MM / 3)))
    return stop("target reached");
#endif
  if (jammed(now)) return;
  const uint8_t duty = speedNow(now);
  if (duty != appliedPwm) drive(dir, duty);
}

int8_t direction() { return dir; }

bool isGoto() { return dir != 0 && !isnan(target); }

const char* sourceName() { return dir ? "APP" : "NONE"; }

uint8_t pwm() { return appliedPwm; }

}  // namespace motor
