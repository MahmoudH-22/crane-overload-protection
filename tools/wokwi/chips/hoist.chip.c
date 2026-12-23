/**
 * @file hoist.chip.c
 * @brief Wokwi custom chip: GA25-370 gear motor + drum + hook, with its Hall encoder and the top limit switch.
 *
 * Reads the L298N outputs on M1 / M2 (PWM), turns them into a hook speed (≈ 45 mm/s at PWM 200, nothing below a
 * duty of 25 %), moves the hook between the table (0 mm) and the pulley (352 mm), and:
 *   - ENC_A / ENC_B: quadrature, 15 A-rising edges per mm, A leads B while lifting (like the real encoder)
 *   - LS_NC: copies LS_COM while the top limit switch is closed; opens (LOW) at h >= 349 mm
 * Slider "jam" blocks the drum: the motor is driven but the encoder stops (the Uno should report JAM).
 */
#include "wokwi-api.h"
#include <math.h>
#include <stdlib.h>

#define STEPS_PER_MM 60.0f   /* 15 A-rising edges per mm x 4 quadrature steps */
#define FULL_SPEED_MM_S 64.0f
#define DEAD_DUTY 0.25f
#define PULLEY_MM 352.0f
#define LIMIT_OPEN_MM 349.0f
#define TICK_US 10000

/** State of the hoist. */
typedef struct {
  pin_t m1, m2, com, nc, a, b;
  uint32_t jam;
  uint64_t last_ns[2], high_ns[2], window_ns;
  uint32_t level[2];
  float speed;          /* mm/s, + = lifting */
  int32_t steps;        /* hook position in quadrature steps (60 per mm) */
  uint32_t period_us;   /* current encoder step period, 0 = stopped */
  timer_t tick, edge;
} chip_t;

/** Hook height in mm. @param c Chip state. @return Height. */
static float height(chip_t *c) { return c->steps / STEPS_PER_MM; }

/** Updates the limit switch output: closed = LS_NC follows LS_COM. @param c Chip state. */
static void update_switch(chip_t *c) {
  const int closed = height(c) < LIMIT_OPEN_MM;
  pin_write(c->nc, closed ? pin_read(c->com) : LOW);
}

/** Records the high time of M1 / M2 for the duty measurement. */
static void on_motor_pin(void *user_data, pin_t pin, uint32_t value) {
  chip_t *c = user_data;
  const int i = pin == c->m1 ? 0 : 1;
  const uint64_t now = get_sim_nanos();
  if (c->level[i]) c->high_ns[i] += now - c->last_ns[i];
  c->last_ns[i] = now;
  c->level[i] = value;
}

/** Limit switch input changed. */
static void on_com(void *user_data, pin_t pin, uint32_t value) {
  (void)pin;
  (void)value;
  update_switch(user_data);
}

/** One encoder quadrature step in the direction of motion. */
static void on_edge(void *user_data) {
  chip_t *c = user_data;
  const float h = height(c);
  if ((c->speed > 0 && h >= PULLEY_MM) || (c->speed < 0 && h <= 0)) return;  /* hook at a hard stop */
  c->steps += c->speed > 0 ? 1 : -1;
  const int q = ((c->steps % 4) + 4) % 4;  /* (A,B): 0 = 00, 1 = 10, 2 = 11, 3 = 01 -> A leads B when lifting */
  pin_write(c->a, q == 1 || q == 2);
  pin_write(c->b, q == 2 || q == 3);
  update_switch(c);
}

/** Every 10 ms: duty of M1 / M2 -> speed -> encoder step rate. */
static void on_tick(void *user_data) {
  chip_t *c = user_data;
  const uint64_t now = get_sim_nanos();
  float duty[2];
  for (int i = 0; i < 2; i++) {
    if (c->level[i]) c->high_ns[i] += now - c->last_ns[i];
    c->last_ns[i] = now;
    duty[i] = now > c->window_ns ? (float)c->high_ns[i] / (float)(now - c->window_ns) : 0;
    c->high_ns[i] = 0;
  }
  c->window_ns = now;
  const float drive = duty[0] - duty[1];
  const float mag = fabsf(drive);
  float v = mag < DEAD_DUTY ? 0 : (mag - DEAD_DUTY) / (1 - DEAD_DUTY) * FULL_SPEED_MM_S;
  if (drive < 0) v = -v;
  if (attr_read(c->jam)) v = 0;
  const float h = height(c);
  if ((v > 0 && h >= PULLEY_MM) || (v < 0 && h <= 0)) v = 0;
  c->speed = v;
  const uint32_t period = v == 0 ? 0 : (uint32_t)(1e6f / (fabsf(v) * STEPS_PER_MM));
  if (period == 0) {
    if (c->period_us) timer_stop(c->edge);
    c->period_us = 0;
  } else if (c->period_us == 0 || period * 20 < c->period_us * 19 || period * 20 > c->period_us * 21) {
    timer_start(c->edge, period, true);  /* restart only when the rate changed by more than 5 % */
    c->period_us = period;
  }
}

/** Creates the hoist: hook on the table (0 mm), encoder 00, limit switch closed. */
void chip_init(void) {
  chip_t *c = calloc(1, sizeof(chip_t));
  c->m1 = pin_init("M1", INPUT_PULLDOWN);
  c->m2 = pin_init("M2", INPUT_PULLDOWN);
  c->com = pin_init("LS_COM", INPUT_PULLDOWN);
  c->nc = pin_init("LS_NC", OUTPUT_LOW);
  c->a = pin_init("ENC_A", OUTPUT_LOW);
  c->b = pin_init("ENC_B", OUTPUT_LOW);
  c->jam = attr_init("jam", 0);
  const pin_watch_config_t wm = {.edge = BOTH, .pin_change = on_motor_pin, .user_data = c};
  pin_watch(c->m1, &wm);
  pin_watch(c->m2, &wm);
  const pin_watch_config_t wc = {.edge = BOTH, .pin_change = on_com, .user_data = c};
  pin_watch(c->com, &wc);
  const timer_config_t te = {.callback = on_edge, .user_data = c};
  c->edge = timer_init(&te);
  const timer_config_t tt = {.callback = on_tick, .user_data = c};
  c->tick = timer_init(&tt);
  timer_start(c->tick, TICK_US, true);
  update_switch(c);
}
