/**
 * @file hc05app.chip.c
 * @brief Wokwi custom chip: the HC-05 module together with the phone app, so the crane can be driven in the simulator.
 *
 * Real HC-05 pins: VCC, GND, TXD (-> Uno D8), RXD (<- Uno D9), STATE (HIGH = phone connected), EN (unused).
 * Simulator-only pins: LIFT, LOWER, STOP, GO, RESET, TARE, each to a push button to GND.
 * It speaks the crane_link.h lines like the app's BluetoothGateway:
 *   - LIFT / LOWER held: "C,id,LIFT" every 250 ms, STOP on release (hold-to-run)
 *   - GO: "C,id,GOTO,<mm>" every 250 ms until |h - target| <= 3 mm (then STOP), STOP, or a refusal
 *   - RESET / TARE once per press, SET_MAX when the "max" slider moves, PING every second
 * Everything the Uno sends (live data once a second, every ack and event) is printed in the Chips Console.
 */
#include "wokwi-api.h"
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#define TXQ 1024
#define BTN_COUNT 6

enum { B_LIFT, B_LOWER, B_STOP, B_GO, B_RESET, B_TARE };
static const char *BTN_NAMES[BTN_COUNT] = {"LIFT", "LOWER", "STOP", "GO", "RESET", "TARE"};

/** State of the HC-05 + app. */
typedef struct {
  pin_t btn[BTN_COUNT];
  uint8_t was_down[BTN_COUNT];
  uart_dev_t uart;
  char txq[TXQ];
  uint32_t head, tail;
  uint8_t chunk[64];
  int busy;
  char rx[128];
  uint32_t rx_len;
  uint32_t id;
  int hold;           /* +1 LIFT held, -1 LOWER held, 0 none */
  int go_active;
  float go_target;
  uint32_t goto_attr, max_attr;
  float max_sent;
  uint32_t ticks;     /* 10 ms ticks */
  char live[128];     /* last live line body */
  char sensors[64];
} chip_t;

/** Sends the next queued bytes if the UART is free. @param c Chip state. */
static void kick(chip_t *c) {
  if (c->busy || c->head == c->tail) return;
  uint32_t n = 0;
  while (c->tail != c->head && n < sizeof c->chunk) {
    c->chunk[n++] = (uint8_t)c->txq[c->tail];
    c->tail = (c->tail + 1) % TXQ;
  }
  c->busy = 1;
  uart_write(c->uart, c->chunk, n);
}

/** UART finished a chunk. */
static void on_write_done(void *user_data) {
  chip_t *c = user_data;
  c->busy = 0;
  kick(c);
}

/** Queues "C,<id>,<cmd>[,<value>]*XX\n". @param c Chip state. @param cmd Command. @param value Text or NULL. */
static void send_cmd(chip_t *c, const char *cmd, const char *value) {
  char body[64], line[72];
  c->id = (c->id + 1) % 65536;
  if (value) snprintf(body, sizeof body, "C,%u,%s,%s", (unsigned)c->id, cmd, value);
  else snprintf(body, sizeof body, "C,%u,%s", (unsigned)c->id, cmd);
  uint8_t x = 0;
  for (const char *p = body; *p; p++) x ^= (uint8_t)*p;
  snprintf(line, sizeof line, "%s*%02X\n", body, x);
  for (const char *p = line; *p; p++) {
    const uint32_t next = (c->head + 1) % TXQ;
    if (next == c->tail) break;  /* queue full: drop the rest */
    c->txq[c->head] = *p;
    c->head = next;
  }
  kick(c);
}

/** Splits a body on commas in place. @return Number of fields (max n). */
static int split(char *s, char **f, int n) {
  int k = 0;
  f[k++] = s;
  for (char *p = s; *p && k < n; p++)
    if (*p == ',') {
      *p = '\0';
      f[k++] = p + 1;
    }
  return k;
}

/** Stops a GO move. @param c Chip state. @param why Text for the console. */
static void end_goto(chip_t *c, const char *why) {
  if (!c->go_active) return;
  c->go_active = 0;
  send_cmd(c, "STOP", NULL);
  printf("GO ended: %s\n", why);
}

/** A complete line from the Uno (checksum checked here). @param c Chip state. */
static void on_line(chip_t *c) {
  char *line = c->rx;
  size_t n = strlen(line);
  if (n && line[n - 1] == '\r') line[--n] = '\0';
  if (n < 4 || line[n - 3] != '*') return;
  const unsigned want = (unsigned)strtoul(line + n - 2, NULL, 16);
  line[n - 3] = '\0';
  uint8_t x = 0;
  for (const char *p = line; *p; p++) x ^= (uint8_t)*p;
  if (x != want) {
    printf("bad checksum: %s\n", line);
    return;
  }
  char copy[128];
  strncpy(copy, line, sizeof copy - 1);
  copy[sizeof copy - 1] = '\0';
  char *f[14];
  const int k = split(line, f, 14);
  if (f[0][0] == 'L' && k >= 12) {  /* L,t,kg,max,h,a,top,st,mode,src,us,obs */
    snprintf(c->live, sizeof c->live, "kg %s / max %s | h %s mm | IR %s | %s (%s) | us %s mm | obstacle %s",
             f[2], f[3], *f[4] ? f[4] : "-", f[6][0] == '1' ? "TOP" : "clear", f[7], f[9], *f[10] ? f[10] : "-",
             f[11][0] == '1' ? "YES" : "no");
    if (c->go_active && *f[4]) {
      const float h = strtof(f[4], NULL);
      if (h - c->go_target <= 3.0f && c->go_target - h <= 3.0f) {
        c->go_active = 0;
        send_cmd(c, "STOP", NULL);
        printf("Reached %.0f mm\n", c->go_target);
      }
    }
  } else if (f[0][0] == 'A' && k >= 4) {
    printf("ACK  id %s %s %s\n", f[1], f[2][0] == '1' ? "OK" : "REFUSED", f[3]);
    if (f[2][0] != '1') end_goto(c, f[3]);
  } else if (f[0][0] == 'E' && k >= 4) {
    printf("EVENT %s (kg %s)\n", f[2], f[3]);
  } else if (f[0][0] == 'S' && k >= 2) {
    if (strcmp(c->sensors, f[1]) != 0) {
      strncpy(c->sensors, f[1], sizeof c->sensors - 1);
      printf("Crane reports fitted: %s\n", f[1]);
    }
  } else {
    printf("? %s\n", copy);
  }
}

/** A byte from the Uno (HC-05 RXD side). */
static void on_rx(void *user_data, uint8_t byte) {
  chip_t *c = user_data;
  if (byte == '\n') {
    c->rx[c->rx_len] = '\0';
    on_line(c);
    c->rx_len = 0;
  } else if (c->rx_len < sizeof c->rx - 1) {
    c->rx[c->rx_len++] = (char)byte;
  } else {
    c->rx_len = 0;
  }
}

/** Every 10 ms: buttons, repeats every 250 ms, PING + console line every second. */
static void on_tick(void *user_data) {
  chip_t *c = user_data;
  c->ticks++;
  for (int i = 0; i < BTN_COUNT; i++) {
    const int down = pin_read(c->btn[i]) == LOW;
    const int pressed = down && !c->was_down[i], released = !down && c->was_down[i];
    c->was_down[i] = (uint8_t)down;
    if (pressed) printf("[%s]\n", BTN_NAMES[i]);
    if ((i == B_LIFT || i == B_LOWER) && pressed) {
      c->go_active = 0;
      c->hold = i == B_LIFT ? 1 : -1;
      send_cmd(c, i == B_LIFT ? "LIFT" : "LOWER", NULL);
    }
    if ((i == B_LIFT || i == B_LOWER) && released && c->hold == (i == B_LIFT ? 1 : -1)) {
      c->hold = 0;
      send_cmd(c, "STOP", NULL);
    }
    if (i == B_STOP && pressed) {
      c->hold = 0;
      c->go_active = 0;
      send_cmd(c, "STOP", NULL);
    }
    if (i == B_GO && pressed) {
      if (c->go_active) {
        end_goto(c, "cancelled");
      } else {
        char v[16];
        c->go_target = (float)(int)(attr_read_float(c->goto_attr) + 0.5f);
        snprintf(v, sizeof v, "%d.000", (int)c->go_target);
        c->go_active = 1;
        c->hold = 0;
        printf("GO to %s mm\n", v);
        send_cmd(c, "GOTO", v);
      }
    }
    if (i == B_RESET && pressed) send_cmd(c, "RESET", NULL);
    if (i == B_TARE && pressed) send_cmd(c, "TARE", NULL);
  }
  if (c->ticks % 25 == 0) {
    if (c->hold) send_cmd(c, c->hold > 0 ? "LIFT" : "LOWER", NULL);
    if (c->go_active) {
      char v[16];
      snprintf(v, sizeof v, "%d.000", (int)c->go_target);
      send_cmd(c, "GOTO", v);
    }
  }
  const float max = attr_read_float(c->max_attr);
  if (c->ticks % 30 == 0 && (max - c->max_sent > 0.01f || c->max_sent - max > 0.01f)) {
    char v[16];
    snprintf(v, sizeof v, "%d.%03d", (int)max, (int)((max - (int)max) * 1000 + 0.5f));
    c->max_sent = max;
    send_cmd(c, "SET_MAX", v);
  }
  if (c->ticks % 100 == 0) {
    send_cmd(c, "PING", NULL);
    if (c->live[0]) printf("%s\n", c->live);
  }
}

/** Creates the HC-05 + app: connected (STATE HIGH), UART 9600 on TXD / RXD. */
void chip_init(void) {
  chip_t *c = calloc(1, sizeof(chip_t));
  pin_init("STATE", OUTPUT_HIGH);
  pin_init("EN", INPUT);
  for (int i = 0; i < BTN_COUNT; i++) c->btn[i] = pin_init(BTN_NAMES[i], INPUT_PULLUP);
  c->goto_attr = attr_init_float("gotoMm", 200);
  c->max_attr = attr_init_float("maxKg", 1.5);
  c->max_sent = 1.5f;
  const uart_config_t u = {.rx = pin_init("RXD", INPUT), .tx = pin_init("TXD", INPUT_PULLUP), .baud_rate = 9600,
                           .rx_data = on_rx, .write_done = on_write_done, .user_data = c};
  c->uart = uart_init(&u);
  const timer_config_t t = {.callback = on_tick, .user_data = c};
  timer_start(timer_init(&t), 10000, true);
  printf("HC-05 + app ready. Hold LIFT / LOWER, set the GO slider then press GO, STOP, RESET, TARE.\n");
}
