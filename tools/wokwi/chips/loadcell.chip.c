/**
 * @file loadcell.chip.c
 * @brief Wokwi custom chip: 5 kg load cell (1 mV/V, 5 V excitation) + AD620 (RG 180 Ω, G = 275.4) with its REF at
 * 1.56 V from the LM358 follower. OUT = 1.56 V + 0.2754 V per kg (the 16 kΩ / 1 µF filter is not modelled).
 * This matches the firmware's default calibration, so the weight is right without calibrating.
 */
#include "wokwi-api.h"
#include <stdlib.h>

/** State of the board. */
typedef struct {
  pin_t out;
  uint32_t kg;
} chip_t;

/** Every 20 ms: output voltage from the weight slider. */
static void on_tick(void *user_data) {
  chip_t *c = user_data;
  const float gain = 1.0f + 49400.0f / 180.0f;
  const float volts_per_kg = (1.0e-3f * 5.0f / 5.0f) * gain;
  pin_dac_write(c->out, 1.56f + volts_per_kg * attr_read_float(c->kg));
}

/** Creates the board. */
void chip_init(void) {
  chip_t *c = malloc(sizeof(chip_t));
  c->out = pin_init("OUT", ANALOG);
  c->kg = attr_init_float("kg", 0);
  pin_dac_write(c->out, 1.56f);
  const timer_config_t t = {.callback = on_tick, .user_data = c};
  timer_start(timer_init(&t), 20000, true);
}
