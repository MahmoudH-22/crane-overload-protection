/**
 * @file crane_state.cpp
 * @brief Crane state and safety: see crane_state.h.
 */
#include "crane_state.h"

#include "app_link.h"
#include "config.h"
#include "encoder.h"
#include "ir_sensor.h"
#include "load_cell.h"
#include "motor.h"

namespace crane {

float maxKg = MAX_LIMIT_KG;
float kg = 0;
bool overload = false;
bool top = false;
bool jam = false;
uint8_t overCount = 0;

const char* stateName() {
  if (jam) return "JAM";
  if (overload) return "OVERLOAD";
  if (motor::direction() > 0) return "LIFTING";
  if (motor::direction() < 0) return "LOWERING";
  if (atTop()) return "TOP";
  return "IDLE";
}

float heightMm() {
#if HAS_ENCODER
  return encoder::heightMm();
#else
  return START_HEIGHT_MM;
#endif
}

bool atTop() {
#if HAS_ENCODER
  if (encoder::heightMm() >= TOP_MM) return true;
#endif
  return top;
}

void safetyTick() {
#if HAS_LOAD_CELL
  kg = load_cell_with_conditioning::weightKg();
#endif
  overCount = kg > maxKg ? min(overCount + 1, 255) : 0;
  if (!overload && overCount >= OVERLOAD_READINGS) {
    overload = true;
    link::event("OVERLOAD", kg);
  }
}

void updateTop() {
#if HAS_IR
  if (load_ir_detection::update()) {
    top = load_ir_detection::detected();
    if (top) link::event("TOP", kg);
  }
#endif
}

}  // namespace crane
