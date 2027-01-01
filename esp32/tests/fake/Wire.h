// Simulated I2C buses: ADS1115s at 0x48 and 0x49, and a 16x2 screen on a PCF8574 at 0x27 on the second bus.
#pragma once
#include <Arduino.h>
#include <vector>
struct FakeAds {
  bool present = true;
  double volts[4] = {3.3, 3.3, 3.3, 3.3};
  uint8_t reg = 0; uint16_t config = 0x8583; int16_t result = 0;
  unsigned long doneAt = 0; bool busy = false; int channel = 4; double fullScale = 4.096;
  void write(const std::vector<uint8_t> &d);
  std::vector<uint8_t> read();
};
struct FakeLcd {
  bool present = true; int nacks = 0; bool light = false, high = true, eWas = false, cg = false;
  int threes = 0, lastThrees = 0; uint8_t bits = 0, addr = 0, pinsWas = 0; bool four = false;
  uint8_t ram[128], glyph[64];
  FakeLcd() { memset(ram, ' ', sizeof ram); }
  void pins(uint8_t p);
  void byte(uint8_t v, bool rs);
  std::string row(int r) const { return std::string((const char *)&ram[r * 0x40], 16); }
};
extern FakeAds ads, ads2; extern FakeLcd screen;
class TwoWire {
  uint8_t addr = 0; std::vector<uint8_t> tx, rx;
public:
  const int bus; TwoWire(int b) : bus(b) {}
  static FakeAds *adsAt(uint8_t a) { return a == 0x48 ? &ads : a == 0x49 ? &ads2 : nullptr; }
  void begin(int sda, int scl) { if (sda != (bus ? 41 : 8) || scl != (bus ? 42 : 9)) { puts("WRONG I2C PINS"); exit(1); } }
  void setTimeOut(uint16_t) {}
  void beginTransmission(uint8_t a) { addr = a; tx.clear(); }
  size_t write(uint8_t b) { tx.push_back(b); return 1; }
  uint8_t endTransmission() {
    if (bus == 0) { FakeAds *a = adsAt(addr); if (!a || !a->present) return 2; a->write(tx); return 0; }
    if (addr == 0x27 && screen.present && screen.nacks > 0) { --screen.nacks; return 2; }
    if (addr == 0x27 && screen.present) { for (uint8_t b : tx) screen.pins(b); return 0; }
    return 2;
  }
  uint8_t requestFrom(uint8_t a, uint8_t n) { rx.clear(); FakeAds *d = adsAt(a); if (bus || !d || !d->present) return 0; rx = d->read(); return n; }
  int read() { int v = rx.front(); rx.erase(rx.begin()); return v; }
};
extern TwoWire Wire, Wire1;
