/**
 * @file sim_bt_serial.cpp
 * @brief Wokwi only: D8 receiver decoded from pin-change edges, sender through AltSoftSerial. See sim_bt_serial.h.
 */
#include "sim_bt_serial.h"

#include <AltSoftSerial.h>

/** Ultrasonic echo handler (ultrasonic.cpp, renamed by make_project.py); weak so a build without it still links. */
namespace ultrasonic {
void ultrasonic_echo_isr() __attribute__((weak));
}

namespace {
AltSoftSerial tx;                   ///< sender on D9 (its D8 receiver stays silent in Wokwi)
uint32_t slotMul = 630;             ///< 65536 / bit time in us (9600 baud: 104.2 us -> 629); no division in the ISR
uint16_t halfBit = 52;              ///< half a bit time in us, for rounding
volatile uint8_t buf[64];           ///< received bytes
volatile uint8_t head = 0, tail = 0;
volatile bool inFrame = false;      ///< between a start bit and the end of its stop bit
volatile unsigned long tStart = 0;  ///< micros() at the start bit's falling edge
volatile uint8_t nextBit = 1;       ///< next bit slot to fill (1..8 = data bits, LSB first)
volatile uint8_t level = 0;         ///< line level since the last edge
volatile uint8_t value = 0;         ///< data bits so far
uint8_t prevB = 0xFF;               ///< PINB at the last interrupt

/**
 * Bit slot of a moment in the current frame (0 = start bit), rounded.
 * @param t micros() of the moment.
 * @return Slot number.
 */
uint32_t slotAt(unsigned long t) { return ((t - tStart + halfBit) * slotMul) >> 16; }

/**
 * Fills data slots up to (not including) slot `upTo` with the current level.
 * @param upTo First slot not filled.
 * @return Nothing.
 */
void fillTo(uint32_t upTo) {
  while (nextBit < upTo && nextBit <= 8) {
    if (level) value |= (uint8_t)(1 << (nextBit - 1));
    nextBit++;
  }
}

/**
 * Ends the current frame and stores its byte.
 * @return Nothing.
 */
void finish() {
  fillTo(9);
  const uint8_t next = (head + 1) % sizeof buf;
  if (next != tail) {
    buf[head] = value;
    head = next;
  }
  inFrame = false;
}

/**
 * One edge on D8.
 * @param high New level.
 * @param t micros() of the edge.
 * @return Nothing.
 */
void onEdge(uint8_t high, unsigned long t) {
  if (inFrame) {
    const uint32_t k = slotAt(t);
    if (k >= 10) {
      finish();  // stop bit over: this edge belongs to the next frame
    } else {
      fillTo(k);
      level = high;
      return;
    }
  }
  if (!high) {  // falling edge = start bit
    inFrame = true;
    tStart = t;
    nextBit = 1;
    value = 0;
    level = 0;
  }
}
}  // namespace

/**
 * Port-B pin change: D8 (HC-05 TXD) for the receiver, D11 (echo) for the ultrasonic part.
 */
ISR(PCINT0_vect) {
  const unsigned long now = micros();
  const uint8_t b = PINB;
  const uint8_t changed = b ^ prevB;
  prevB = b;
  if ((changed & bit(0))) onEdge(b & bit(0), now);
  if ((changed & bit(3)) && ultrasonic::ultrasonic_echo_isr) ultrasonic::ultrasonic_echo_isr();
}

void SimBtSerial::begin(long baud) {
  slotMul = (uint32_t)((65536UL * (baud / 100) + 5000) / 10000);
  halfBit = (uint16_t)(500000L / baud);
  tx.begin(baud);
  pinMode(8, INPUT_PULLUP);
  prevB = PINB;
  PCMSK0 |= bit(PCINT0);  // D8
  PCICR |= bit(PCIE0);
}

int SimBtSerial::available() {
  noInterrupts();
  if (inFrame && slotAt(micros()) >= 10) finish();  // stop bit over with no edge since the last data bit
  const int n = (head - tail + sizeof buf) % sizeof buf;
  interrupts();
  return n;
}

int SimBtSerial::read() {
  if (!available()) return -1;
  const uint8_t c = buf[tail];
  tail = (tail + 1) % sizeof buf;
  return c;
}

size_t SimBtSerial::print(const char *s) { return tx.print(s); }
