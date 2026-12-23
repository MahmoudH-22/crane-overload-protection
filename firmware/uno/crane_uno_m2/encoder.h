/**
 * @file encoder.h
 * @brief Motor Hall encoder -> hook height in mm (D7 = A, D10 = B).
 *
 * A pin-change interrupt on D7 counts every rising edge of A; B, read at that moment, gives the direction
 * (docs/exp/05-motor-l298n-encoder.md section 4). 495 edges per drum turn, about 15 per mm of rope.
 * The count is relative: the height starts at START_HEIGHT_MM at power-up (hook on the table).
 */
#pragma once
#include <Arduino.h>

namespace encoder {

/**
 * Sets the pins and enables the pin-change interrupt on D7.
 * @return Nothing.
 */
void begin();

/**
 * Pulses counted since power-up (+ lifting, - lowering, times ENC_SIGN).
 * @return Signed pulse count.
 */
long pulses();

/**
 * Hook height from the count.
 * @return Height in mm (START_HEIGHT_MM at power-up).
 */
float heightMm();

}  // namespace encoder
