/**
 * @file sonar.chip.c
 * @brief Wokwi custom chip: HC-SR04 hanging under the basket, pointing down.
 *
 * Distance = hook height minus the height of the object under the load (slider). After a Trig pulse, ECHO goes HIGH
 * for distance x 5.83 us (343 m/s there and back). Closer than 20 mm: no echo at all, like the real sensor's blind
 * zone. Simulator only: the hook height comes from the hoist's encoder lines (ENC_A / ENC_B), counted like the
 * firmware does (A rising with B LOW = +1, 15 counts per mm, 0 at power-up).
 */
#include "wokwi-api.h"
#include <stdlib.h>

#define COUNTS_PER_MM 15.0f

/** State of the sensor. */
typedef struct {
  pin_t trig, echo, a, b;
  uint32_t object;
  int32_t count;
  timer_t timer;
  int phase;          /* 0 idle, 1 waiting to start the echo, 2 echo HIGH */
  uint32_t echo_us;
} chip_t;

/** Encoder A rising: one count up or down. */
static void on_a(void *user_data, pin_t pin, uint32_t value) {
  (void)pin;
  (void)value;
  chip_t *c = user_data;
  c->count += pin_read(c->b) ? -1 : 1;
}

/** Timer: start the echo pulse, then end it. */
static void on_timer(void *user_data) {
  chip_t *c = user_data;
  if (c->phase == 1) {
    pin_write(c->echo, HIGH);
    c->phase = 2;
    timer_start(c->timer, c->echo_us, false);
  } else {
    pin_write(c->echo, LOW);
    c->phase = 0;
  }
}

/** End of the Trig pulse: measure. */
static void on_trig(void *user_data, pin_t pin, uint32_t value) {
  (void)pin;
  (void)value;
  chip_t *c = user_data;
  if (c->phase) return;
  const float d = c->count / COUNTS_PER_MM - attr_read_float(c->object);
  if (d < 20.0f) return;  /* blind zone: no echo */
  c->echo_us = (uint32_t)(d * 5.83f);
  c->phase = 1;
  timer_start(c->timer, 250, false);  /* the 8 x 40 kHz burst before the echo starts */
}

/** Creates the sensor, hook on the table. */
void chip_init(void) {
  chip_t *c = calloc(1, sizeof(chip_t));
  c->trig = pin_init("TRIG", INPUT_PULLDOWN);
  c->echo = pin_init("ECHO", OUTPUT_LOW);
  c->a = pin_init("ENC_A", INPUT);
  c->b = pin_init("ENC_B", INPUT);
  c->object = attr_init_float("objectMm", 0);
  const timer_config_t t = {.callback = on_timer, .user_data = c};
  c->timer = timer_init(&t);
  const pin_watch_config_t w = {.edge = FALLING, .pin_change = on_trig, .user_data = c};
  pin_watch(c->trig, &w);
  const pin_watch_config_t wa = {.edge = RISING, .pin_change = on_a, .user_data = c};
  pin_watch(c->a, &wa);
}
