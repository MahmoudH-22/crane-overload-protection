/**
 * @file pcf8574.chip.c
 * @brief Wokwi custom chip: PCF8574 quasi-bidirectional I/O expander on I2C (address 0x20 + A2..A0 read at start).
 * Writing 1 to a pin = weak pull-up (input / LED off), 0 = drives LOW (LED on, 5V -> LED -> 330 Ω -> pin).
 * Reading returns the actual pin levels (a button to GND reads 0).
 */
#include "wokwi-api.h"
#include <stdio.h>
#include <stdlib.h>

/** State of the expander. */
typedef struct {
  pin_t p[8];
  uint8_t latch;
} chip_t;

/** Applies the output latch to the pins. @param c Chip state. */
static void apply(chip_t *c) {
  for (int i = 0; i < 8; i++) pin_mode(c->p[i], (c->latch >> i) & 1 ? INPUT_PULLUP : OUTPUT_LOW);
}

/** Address match: always ACK. */
static bool on_connect(void *user_data, uint32_t address, bool read) {
  (void)user_data;
  (void)address;
  (void)read;
  return true;
}

/** Master reads: pin levels. */
static uint8_t on_read(void *user_data) {
  chip_t *c = user_data;
  uint8_t v = 0;
  for (int i = 0; i < 8; i++) v |= (pin_read(c->p[i]) ? 1 : 0) << i;
  return v;
}

/** Master writes: new latch. */
static bool on_write(void *user_data, uint8_t data) {
  chip_t *c = user_data;
  c->latch = data;
  apply(c);
  return true;
}

/** Creates the expander: all pins high (inputs), address from A0..A2. */
void chip_init(void) {
  chip_t *c = malloc(sizeof(chip_t));
  char name[3] = "P0";
  for (int i = 0; i < 8; i++) {
    name[1] = (char)('0' + i);
    c->p[i] = pin_init(name, INPUT_PULLUP);
  }
  const pin_t a0 = pin_init("A0", INPUT_PULLDOWN), a1 = pin_init("A1", INPUT_PULLDOWN),
              a2 = pin_init("A2", INPUT_PULLDOWN);
  const uint32_t address = 0x20 | (pin_read(a2) << 2) | (pin_read(a1) << 1) | pin_read(a0);
  c->latch = 0xFF;
  i2c_config_t cfg = {.address = address, .scl = pin_init("SCL", INPUT), .sda = pin_init("SDA", INPUT),
                            .connect = on_connect, .read = on_read, .write = on_write, .user_data = c};
  i2c_init(&cfg);
  printf("PCF8574 at 0x%02X\n", (unsigned)address);
}
