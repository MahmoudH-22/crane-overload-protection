/**
 * @file motor.h
 * @brief Hoist motor through the L298N: runs the moves that commands.cpp accepted, and stops them by itself
 *        (hold-to-run 600 ms, link loss 2 s, OVERLOAD / top while lifting, GOTO arrival, encoder jam).
 *
 * Stopped = brake (IN1 = IN2 = LOW, motor terminals shorted), because the 45:1 spur gearbox can be back-driven
 * by the load. Every move starts slowly (MOTOR_PWM_MIN) and ramps up over MOTOR_RAMP_MS.
 */
#pragma once
#include <Arduino.h>

namespace motor {

/**
 * Sets the L298N pins and brakes.
 * @return Nothing.
 */
void begin();

/**
 * Starts or keeps up an app move (call on every accepted LIFT / LOWER / GOTO repeat).
 * @param dir +1 lift, -1 lower.
 * @param targetMm GOTO target in mm, or NAN for a plain LIFT / LOWER.
 * @return Nothing.
 */
void run(int8_t dir, float targetMm);

/**
 * Brakes and ends the move.
 * @param why Reason, printed on USB ("" = print nothing).
 * @return Nothing.
 */
void stop(const char* why);

/**
 * Automatic stops and speed. Call every loop pass.
 * @return Nothing.
 */
void update();

/**
 * Current direction.
 * @return +1 lifting, -1 lowering, 0 stopped.
 */
int8_t direction();

/**
 * Whether the running move is a GOTO.
 * @return true while a GOTO is running.
 */
bool isGoto();

/**
 * Who started the running move, for the live line.
 * @return "APP" while moving, otherwise "NONE".
 */
const char* sourceName();

/**
 * PWM now applied (0..255), for the USB status line.
 * @return PWM duty.
 */
uint8_t pwm();

}  // namespace motor
