/**
 * @file ultrasonic.cpp
 * @brief HC-SR04 under the basket: see ultrasonic.h.
 */
#include "ultrasonic.h"

#include "app_link.h"
#include "config.h"
#include "crane_state.h"

namespace ultrasonic {

namespace {
volatile unsigned long riseUs = 0;  ///< micros() when Echo went HIGH
volatile unsigned long echoUs = 0;  ///< length of the last echo pulse
volatile bool echoDone = false;     ///< a complete echo pulse was measured

unsigned long triggerMs = 0;  ///< when the running measurement was started
bool waiting = false;         ///< a measurement is running
float distance = NAN;
bool obs = false;
uint8_t obsCount = 0;          ///< consecutive obstacle readings
unsigned long clearSinceMs = 0;
bool clearing = false;

/**
 * Applies one finished measurement: distance and the debounced obstacle flag.
 * @param mm Distance in mm, or NAN for no echo.
 * @return Nothing.
 */
void apply(float mm) {
  distance = (isnan(mm) || mm < US_BLIND_MM) ? NAN : mm;
#if HAS_ENCODER
  const float h = crane::heightMm();
  const bool raw = h >= US_MIN_CHECK_MM && (isnan(distance) || distance < h - US_MARGIN_MM);
#else
  const bool raw = !isnan(mm) && mm < US_NEAR_MM;  // includes "too close to measure"
#endif
  if (raw) {
    clearing = false;
    if (obsCount < 255) obsCount++;
    if (!obs && obsCount >= OBSTACLE_SET_READINGS) {
      obs = true;
      link::event("OBSTACLE", crane::kg);
    }
    return;
  }
  obsCount = 0;
  if (!obs) return;
  if (!clearing) {
    clearing = true;
    clearSinceMs = millis();
  } else if (millis() - clearSinceMs >= OBSTACLE_CLEAR_MS) {
    obs = false;
    clearing = false;
    link::event("OBSTACLE_CLEARED", crane::kg);
  }
}
}  // namespace

static_assert(PIN_US_ECHO == 11, "the interrupt below reads PB3 (D11) directly");

/**
 * Pin-change interrupt for port B: only D11 (Echo) is enabled in PCMSK0. Times the echo pulse.
 */
ISR(PCINT0_vect) {
  const unsigned long now = micros();
  if (PINB & bit(3)) {
    riseUs = now;
  } else {
    echoUs = now - riseUs;
    echoDone = true;
  }
}

void begin() {
  pinMode(PIN_US_TRIG, OUTPUT);
  digitalWrite(PIN_US_TRIG, LOW);
  pinMode(PIN_US_ECHO, INPUT);
  PCMSK0 |= bit(PCINT3);  // D11
  PCICR |= bit(PCIE0);
}

void update() {
  const unsigned long now = millis();
  if (waiting) {
    noInterrupts();
    const bool done = echoDone;
    const unsigned long us = echoUs;
    interrupts();
    if (done) {
      waiting = false;
      apply(us > US_MAX_ECHO_US ? NAN : us / 5.83f);  // mm = us x 0.343 / 2
    } else if (now - triggerMs > US_TIMEOUT_MS) {
      waiting = false;
      apply(NAN);  // no echo
    }
  }
  if (!waiting && now - triggerMs >= US_PERIOD_MS) {
    noInterrupts();
    echoDone = false;
    interrupts();
    digitalWrite(PIN_US_TRIG, HIGH);
    delayMicroseconds(10);  // the 10 us trigger pulse (not a loop delay)
    digitalWrite(PIN_US_TRIG, LOW);
    triggerMs = now;
    waiting = true;
  }
}

float distanceMm() { return distance; }

bool obstacle() { return obs; }

}  // namespace ultrasonic
