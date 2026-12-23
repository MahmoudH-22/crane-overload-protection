/**
 * @file sim_bt_serial.h
 * @brief Wokwi only: the HC-05 serial port with a receiver that works in the simulator.
 *
 * Wokwi's AVR emulator does not model Timer1 input capture, so AltSoftSerial never receives on D8 there.
 * SimBtSerial keeps AltSoftSerial for sending (D9, output compare works) and decodes D8 itself with the port-B
 * pin-change interrupt, timing each edge with micros(). D11 (ultrasonic echo) shares that interrupt, so the
 * ultrasonic handler is renamed ultrasonic_echo_isr() in the simulator copy and called from here when D11 changes.
 * make_project.py swaps it in for "AltSoftSerial bt;" in app_link.cpp; the real firmware is not changed.
 */
#pragma once
#include <Arduino.h>

/** The HC-05 port in the simulator: same calls as AltSoftSerial in app_link.cpp. */
class SimBtSerial {
 public:
  /**
   * Starts the sender (AltSoftSerial) and the D8 pin-change receiver.
   * @param baud Bit rate (9600).
   * @return Nothing.
   */
  void begin(long baud);

  /**
   * Number of received bytes waiting (also finishes a byte whose stop bit has passed).
   * @return Bytes ready to read.
   */
  int available();

  /**
   * Takes the next received byte.
   * @return The byte, or -1 if none.
   */
  int read();

  /**
   * Sends text through AltSoftSerial on D9.
   * @param s Zero-terminated text.
   * @return Number of bytes queued.
   */
  size_t print(const char *s);
};
