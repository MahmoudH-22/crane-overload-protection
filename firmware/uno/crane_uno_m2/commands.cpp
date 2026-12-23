/**
 * @file commands.cpp
 * @brief App commands and their safety rules: see commands.h.
 */
#include "commands.h"

#include "app_link.h"
#include "config.h"
#include "crane_link.h"
#include "crane_state.h"
#include "load_cell.h"
#include "motor.h"
#include "ultrasonic.h"

namespace commands {

namespace {
unsigned long lastRefusalMs = 0;  ///< refusals of a repeated command are acked at most once per second
char lastRefusedCmd[8] = "";
const char* lastRefusedReason = "";

/**
 * Refuses a motion command (LIFT / LOWER / GOTO). The app repeats them every 250 ms, so the same refusal is
 * acked at most once per second.
 * @param id Command id.
 * @param cmd Command name.
 * @param reason Refusal reason (NOT_FITTED, OVERLOAD, TOP, JAM, BUSY, RANGE).
 * @return Nothing.
 */
void refuseMotion(long id, const char* cmd, const char* reason) {
  if (strcmp(cmd, lastRefusedCmd) != 0 || strcmp(reason, lastRefusedReason) != 0 || millis() - lastRefusalMs > 1000) {
    link::ack(id, false, reason);
    Serial.print(F("REFUSED "));
    Serial.print(cmd);
    Serial.print(' ');
    Serial.println(reason);
    strncpy(lastRefusedCmd, cmd, sizeof lastRefusedCmd - 1);
    lastRefusedReason = reason;
  }
  lastRefusalMs = millis();
}

#if HAS_MOTOR
/**
 * Why a move in this direction is refused (same order as tools/crane_sim.py).
 * @param dir +1 up, -1 down.
 * @param isGoto true for GOTO (a GOTO may reverse a running GOTO; a plain move may not reverse a plain move).
 * @return Reason, or nullptr when allowed.
 */
const char* motionRefusal(int8_t dir, bool isGoto) {
  if (crane::jam) return "JAM";
  if (dir < 0 && ultrasonic::obstacle()) return "OBSTACLE";
  if (dir > 0 && crane::overload) return "OVERLOAD";
  if (dir > 0 && crane::atTop()) return "TOP";
  if (!isGoto && motor::direction() != 0 && motor::direction() != dir && !motor::isGoto()) return "BUSY";
  return nullptr;
}
#endif

/**
 * LIFT / LOWER (hold-to-run: the app repeats it every 250 ms; the motor stops 600 ms after the last one).
 * @param id Command id.
 * @param cmd LIFT or LOWER.
 * @return Nothing.
 */
void move(long id, const char* cmd) {
#if HAS_MOTOR
  const int8_t dir = strcmp(cmd, "LIFT") == 0 ? 1 : -1;
  const char* reason = motionRefusal(dir, false);
  if (reason) return refuseMotion(id, cmd, reason);
#if HAS_ENCODER
  if (dir < 0 && crane::heightMm() <= BOTTOM_MM) return;  // at the soft bottom limit: nothing to do, no ack
#endif
  motor::run(dir, NAN);
#else
  refuseMotion(id, cmd, "NOT_FITTED");
#endif
}

/**
 * GOTO: drive to a height and stop there within GOTO_TOL_MM (repeated like LIFT / LOWER). Needs the encoder.
 * @param id Command id.
 * @param valueText Target in mm (GOTO_MIN_MM .. TOP_MM).
 * @return Nothing.
 */
void goTo(long id, const char* valueText) {
#if HAS_MOTOR && HAS_ENCODER
  const float target = crane_link::isNumber(valueText) ? atof(valueText) : -1;
  if (target < GOTO_MIN_MM || target > TOP_MM) return refuseMotion(id, "GOTO", "RANGE");
  const float diff = target - crane::heightMm();
  if (fabs(diff) <= GOTO_TOL_MM) {
    if (motor::isGoto()) motor::stop("target reached");
    return;  // already there: nothing to do, no ack in the contract
  }
  const int8_t dir = diff > 0 ? 1 : -1;
  const char* reason = motionRefusal(dir, true);
  if (reason) return refuseMotion(id, "GOTO", reason);
  motor::run(dir, target);
#else
  (void)valueText;
  refuseMotion(id, "GOTO", "NOT_FITTED");
#endif
}

/**
 * RESET: clears OVERLOAD, but only below RESET_FRACTION of max.
 * @param id Command id.
 * @return Nothing.
 */
void reset(long id) {
  if (crane::overload && crane::kg >= RESET_FRACTION * crane::maxKg) {
    link::ack(id, false, "OVERLOAD");
    return;
  }
  const bool had = crane::overload;
  crane::overload = false;
  crane::jam = false;
  crane::overCount = 0;
  link::ack(id, true, "");
  if (had) link::event("OVERLOAD_CLEARED", crane::kg);
  link::event("RESET", crane::kg);
}

/**
 * TARE: zeroes the scale, only when IDLE.
 * @param id Command id.
 * @return Nothing.
 */
void tare(long id) {
  if (strcmp(crane::stateName(), "IDLE") != 0) {
    link::ack(id, false, "BUSY");
    return;
  }
#if HAS_LOAD_CELL
  load_cell_with_conditioning::tareQuick();
#endif
  link::ack(id, true, "");
  link::event("TARE", 0);
}

/**
 * SET_MAX: new overload limit, MIN_LIMIT_KG..MAX_LIMIT_KG (above is clamped, below is refused).
 * @param id Command id.
 * @param valueText Limit in kg.
 * @return Nothing.
 */
void setMax(long id, const char* valueText) {
  if (!crane_link::isNumber(valueText) || atof(valueText) < MIN_LIMIT_KG) {
    link::ack(id, false, "RANGE");
    return;
  }
  crane::maxKg = min((float)atof(valueText), MAX_LIMIT_KG);
  link::ack(id, true, "");
  link::event("MAX_CHANGED", crane::maxKg);
}
}  // namespace

void handle(long id, const char* cmd, const char* valueText) {
  if (strcmp(cmd, "PING") == 0) return;
  if (strcmp(cmd, "STOP") == 0) return motor::stop("app STOP");
  if (strcmp(cmd, "LIFT") == 0 || strcmp(cmd, "LOWER") == 0) return move(id, cmd);  // repeated: not logged
  if (strcmp(cmd, "GOTO") == 0) return goTo(id, valueText);
  Serial.print(F("CMD "));
  Serial.print(id);
  Serial.print(' ');
  Serial.println(cmd);

  if (strcmp(cmd, "RESET") == 0) return reset(id);
  if (strcmp(cmd, "TARE") == 0) return tare(id);
  if (strcmp(cmd, "SET_MAX") == 0) return setMax(id, valueText);
  link::ack(id, false, "RANGE");  // unknown command
}

}  // namespace commands
