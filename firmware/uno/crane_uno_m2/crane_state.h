/**
 * @file crane_state.h
 * @brief Crane state and the safety rules that run on their own (overload latch). Same rules as tools/crane_sim.py.
 *
 * Commands that change the state (RESET, TARE, SET_MAX...) are in commands.h.
 */
#pragma once
#include <Arduino.h>

namespace crane {

extern float maxKg;        ///< overload limit set by the app (MIN_LIMIT_KG .. MAX_LIMIT_KG)
extern float kg;           ///< latest weight
extern bool overload;      ///< OVERLOAD latched (cleared only by RESET below 95 % of max)
extern bool top;           ///< hook at the top (IR)
extern bool jam;           ///< JAM latched (encoder not counting while driven); cleared by RESET
extern uint8_t overCount;  ///< consecutive readings above max

/**
 * State name for the live line.
 * @return JAM, OVERLOAD, LIFTING, LOWERING, TOP or IDLE (ESTOP needs the E-stop sense, not fitted yet).
 */
const char* stateName();

/**
 * Whether lifting must stop / be refused: IR top sensor, or the encoder height at TOP_MM.
 * @return true at the top.
 */
bool atTop();

/**
 * Hook height for the live line and GOTO.
 * @return Height in mm (START_HEIGHT_MM without the encoder).
 */
float heightMm();

/**
 * Safety step, every SAFETY_MS: reads the weight and latches OVERLOAD after OVERLOAD_READINGS readings above max.
 * @return Nothing.
 */
void safetyTick();

/**
 * Reads the IR sensor and sends a TOP event when the hook reaches the top. Call every loop.
 * @return Nothing.
 */
void updateTop();

}  // namespace crane
