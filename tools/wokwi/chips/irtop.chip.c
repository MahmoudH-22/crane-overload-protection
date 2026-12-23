/**
 * @file irtop.chip.c
 * @brief Wokwi custom chip: FC-51 IR module at the arm tip. OUT is active LOW: LOW when the hook is above the trip
 * height, HIGH otherwise.
 *
 * Simulator only: the hook height comes from the hoist's encoder lines (ENC_A / ENC_B, same wires as the Uno's
 * D7 / D10), counted like the firmware does: A rising with B LOW = +1, 15 counts per mm, 0 at power-up.
 */
#include "wokwi-api.h"
#include <stdlib.h>

#define COUNTS_PER_MM 15.0f

/** State of the IR module. */
typedef struct {
  pin_t out, a, b;
  uint32_t trip;
  int32_t count;
} chip_t;

/** Encoder A rising: one count up or down. */
static void on_a(void *user_data, pin_t pin, uint32_t value) {
  (void)pin;
  (void)value;
  chip_t *c = user_data;
  c->count += pin_read(c->b) ? -1 : 1;
}

/** Every 5 ms: compare the hook height with the trip height. */
static void on_tick(void *user_data) {
  chip_t *c = user_data;
  const float mm = c->count / COUNTS_PER_MM;
  pin_write(c->out, mm >= attr_read_float(c->trip) ? LOW : HIGH);
}

/** Creates the module: OUT HIGH (clear), hook on the table. */
void chip_init(void) {
  chip_t *c = calloc(1, sizeof(chip_t));
  c->out = pin_init("OUT", OUTPUT_HIGH);
  c->a = pin_init("ENC_A", INPUT);
  c->b = pin_init("ENC_B", INPUT);
  c->trip = attr_init_float("tripMm", 340);
  const pin_watch_config_t w = {.edge = RISING, .pin_change = on_a, .user_data = c};
  pin_watch(c->a, &w);
  const timer_config_t t = {.callback = on_tick, .user_data = c};
  timer_start(timer_init(&t), 5000, true);
}
