/**
 * @file l298n.chip.c
 * @brief Wokwi custom chip: L298N H-bridge (one channel), logic level only.
 *
 * OUT1 = IN1 AND ENA, OUT2 = IN2 AND ENA, both only while 12V is HIGH (motor supply after the E-STOP).
 * IN1 = IN2 (both LOW or both HIGH) = brake, which the hoist chip reads as "no drive".
 */
#include "wokwi-api.h"
#include <stdlib.h>

/** Pins of one L298N instance. */
typedef struct {
  pin_t in1, in2, ena, v12, out1, out2;
} chip_t;

/** Recomputes both outputs from the inputs. @param c Chip state. */
static void update(chip_t *c) {
  const int on = pin_read(c->ena) && pin_read(c->v12);
  pin_write(c->out1, on && pin_read(c->in1));
  pin_write(c->out2, on && pin_read(c->in2));
}

/** Pin-change callback for every input. @param user_data Chip state. @param pin Pin. @param value New level. */
static void on_change(void *user_data, pin_t pin, uint32_t value) {
  (void)pin;
  (void)value;
  update((chip_t *)user_data);
}

/** Creates the chip: inputs, outputs and a watch on each input. */
void chip_init(void) {
  chip_t *c = malloc(sizeof(chip_t));
  c->in1 = pin_init("IN1", INPUT_PULLDOWN);
  c->in2 = pin_init("IN2", INPUT_PULLDOWN);
  c->ena = pin_init("ENA", INPUT_PULLDOWN);
  c->v12 = pin_init("12V", INPUT_PULLDOWN);
  c->out1 = pin_init("OUT1", OUTPUT_LOW);
  c->out2 = pin_init("OUT2", OUTPUT_LOW);
  const pin_watch_config_t w = {.edge = BOTH, .pin_change = on_change, .user_data = c};
  pin_watch(c->in1, &w);
  pin_watch(c->in2, &w);
  pin_watch(c->ena, &w);
  pin_watch(c->v12, &w);
  update(c);
}
