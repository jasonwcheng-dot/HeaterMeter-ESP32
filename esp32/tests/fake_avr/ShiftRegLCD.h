// Records the text the v4.3 firmware sends to its screen
#pragma once
#include "avr_fake.h"
class ShiftRegLCD : public Print {
public:
  uint8_t ram[2][16]; int col = 0, row = 0, light = 0;
  ShiftRegLCD(int, int, int) { clear(); }
  void clear() { memset(ram, ' ', sizeof ram); col = row = 0; }
  void home() { col = row = 0; }
  void setCursor(int c, int r) { col = c; row = r; }
  using Print::write;
  size_t write(uint8_t c) override { if (row < 2 && col < 16) ram[row][col] = c; ++col; return 1; }
  void write_P(const char *p, int n) { while (n--) write((uint8_t)*p++); }
  void createChar_P(int, const char *) { home(); }
  void blink() {} void noBlink() {} void digitalWrite(int, int) {}
  int getBacklight() { return light; }
  void setBacklight(int v, bool store) { if (store) light = constrain(v, 0, 100); }
};
