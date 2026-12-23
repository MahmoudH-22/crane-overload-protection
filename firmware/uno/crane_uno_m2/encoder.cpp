/**
 * @file encoder.cpp
 * @brief Motor Hall encoder: see encoder.h.
 */
#include "encoder.h"

#include "config.h"

namespace encoder {

namespace {
volatile long count = 0;    ///< A rising edges, signed
volatile uint8_t lastA = 0; ///< A level at the previous interrupt
}  // namespace

static_assert(PIN_ENC_A == 7 && PIN_ENC_B == 10, "the interrupt below reads PD7 (A) and PB2 (B) directly");

/**
 * Pin-change interrupt for port D: only D7 (encoder A) is enabled in PCMSK2. Kept to a few instructions.
 * On a rising edge of A, B LOW counts one way and B HIGH the other.
 */
ISR(PCINT2_vect) {
  const uint8_t a = (PIND >> 7) & 1;
  if (a && !lastA) count += ((PINB >> 2) & 1) ? -ENC_SIGN : ENC_SIGN;
  lastA = a;
}

void begin() {
  pinMode(PIN_ENC_A, INPUT_PULLUP);  // the external 4.7 k pull-ups do the real work
  pinMode(PIN_ENC_B, INPUT_PULLUP);
  lastA = digitalRead(PIN_ENC_A);
  PCMSK2 |= bit(PCINT23);  // D7
  PCICR |= bit(PCIE2);
}

long pulses() {
  noInterrupts();  // a long is 4 bytes: the interrupt must not change it halfway through the read
  const long p = count;
  interrupts();
  return p;
}

float heightMm() { return START_HEIGHT_MM + pulses() / PULSES_PER_MM; }

}  // namespace encoder
