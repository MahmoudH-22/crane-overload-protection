/**
 * @file ultrasonic.h
 * @brief HC-SR04 under the basket, pointing down (Trig D4, Echo D11) -> distance "us" and the obstacle flag "obs".
 *
 * Non-blocking: a 10 us trigger every US_PERIOD_MS, and a pin-change interrupt on D11 times the echo with micros()
 * (the loop never waits for the echo, so the encoder and the HC-05 keep running).
 *
 * Obstacle rule (CLAUDE.md, tools/crane_sim.py):
 *   with the encoder:    obstacle if us < h - 30 mm (or no echo) while h >= 50 mm
 *   without the encoder: obstacle if us < US_NEAR_MM (bench fallback: the height is unknown)
 * Set after 2 readings in a row, cleared by itself after 0.5 s clear (events OBSTACLE / OBSTACLE_CLEARED).
 * While set, LOWER / downward GOTO are refused and a lowering stops (commands.cpp, motor.cpp).
 */
#pragma once
#include <Arduino.h>

namespace ultrasonic {

/**
 * Sets Trig / Echo and enables the pin-change interrupt on D11.
 * @return Nothing.
 */
void begin();

/**
 * Starts a measurement every US_PERIOD_MS, reads the finished one and updates the obstacle flag. Call every loop.
 * @return Nothing.
 */
void update();

/**
 * Latest distance below the basket.
 * @return Distance in mm, or NAN when there was no echo or it was closer than US_BLIND_MM (-> "us": null).
 */
float distanceMm();

/**
 * Debounced obstacle flag.
 * @return true while something is under the load.
 */
bool obstacle();

}  // namespace ultrasonic
