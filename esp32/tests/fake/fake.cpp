#include <Arduino.h>
#include <Wire.h>
#include <Preferences.h>
#include <esp_system.h>
#include <driver/gpio.h>
#include <thread>
thread_local bool clockTicks; thread_local bool webThread; void realDelay(unsigned long ms) { std::this_thread::sleep_for(std::chrono::milliseconds(ms)); }
unsigned long fakeMillis = 5; bool clockStopped;
FakeSerial Serial; FakeEsp ESP; TwoWire Wire(0), Wire1(1); FakeAds ads, ads2; FakeLcd screen;
std::string prefsFile = "/dev/null"; int prefsWrites;
int pinLevel[64]; uint32_t buzzerDuty; int pinOut[64]; uint32_t ledcDuty[64], ledcHz[64], ledcBits[64]; double analogMv[64];
void (*isr[64])(); void attachInterrupt(uint8_t p, void (*f)(), int) { isr[p] = f; }
// As in the ESP32 core, digitalWrite() does nothing until pinMode() has made the pin an output
bool isOutput[64]; int enabledAtBoot;
void digitalWrite(int p, int v) { if (isOutput[p]) pinOut[p] = v; }
void gpio_set_level(gpio_num_t p, uint32_t v) { pinOut[p] = v; }
uint32_t analogReadMilliVolts(uint8_t p) { return p > 10 ? 0 : (uint32_t)lround(max(0., min(3100., analogMv[p]))); }
esp_reset_reason_t resetReason = ESP_RST_POWERON; esp_reset_reason_t esp_reset_reason() { return resetReason; }
struct PinInit { PinInit() { for (int &p : pinLevel) p = HIGH; } } pinInit;
void pinMode(int p, int mode) { if (mode == OUTPUT) { isOutput[p] = true; if (pinOut[p]) ++enabledAtBoot; } }
int digitalRead(int p) { return pinLevel[p]; }
uint32_t buzzerHz; bool ledcAttach(uint8_t p, uint32_t hz, uint8_t bits) { ledcHz[p] = hz; ledcBits[p] = bits; if (p == 40) buzzerHz = hz; return true; }
bool ledcWrite(uint8_t p, uint32_t d) { ledcDuty[p] = d; if (p == 40) buzzerDuty = d; return true; }

void FakeAds::write(const std::vector<uint8_t> &d) {
  if (d.empty()) return;
  reg = d[0];
  if (d.size() == 3 && reg == 1) {
    config = d[1] << 8 | d[2];
    // must be: start, single shot, and the input and range that suit what is wired there
    channel = (config >> 12) & 7; const int range = (config >> 9) & 7;
    const bool sensitive = this == &ads2 && (channel == 0 || channel == 7);
    if (!(config & 0x8000) || !(config & 0x0100) || range != (sensitive ? 5 : 1) || (!sensitive && channel < 4)) { puts("BAD ADS1115 CONFIG"); exit(1); }
    fullScale = sensitive ? 0.256 : 4.096; busy = true; doneAt = fakeMillis + 8;
    if ((config & 0x00e0) != 0x0080) { puts("BAD ADS1115 RATE"); exit(1); }
  }
}
std::vector<uint8_t> FakeAds::read() {
  if (busy && fakeMillis >= doneAt) { busy = false; const double v = channel == 0 ? volts[0] - volts[1] : volts[channel - 4]; result = (int16_t)max(-32768., min(32767., round(v / fullScale * 32768))); }
  uint16_t v = reg == 0 ? (uint16_t)result : (uint16_t)((config & 0x7fff) | (busy ? 0 : 0x8000));
  return {(uint8_t)(v >> 8), (uint8_t)v};
}
// The HD44780 takes the data pins when E falls
void FakeLcd::pins(uint8_t p) {
  light = p & 8;
  if ((pinsWas & 4) && !(p & 4)) {
    uint8_t n = pinsWas >> 4; bool rs = pinsWas & 1;
    // Three 3s then a 2 switch to 4-bit mode from any state, even half way through a byte
    threes = (n == 3 && !rs) ? threes + 1 : 0;
    if (lastThrees >= 3 && n == 2 && !rs) { four = true; high = true; threes = lastThrees = 0; pinsWas = p; return; }
    lastThrees = threes;
    if (!four) ;
    else if (high) { bits = n << 4; high = false; }
    else { high = true; byte(bits | n, rs); }
  }
  pinsWas = p;
}
void FakeLcd::byte(uint8_t v, bool rs) {
  if (rs) { if (cg) glyph[addr++ & 63] = v; else ram[addr++ & 127] = v; }
  else if (v & 0x80) { addr = v & 0x7f; cg = false; }
  else if (v & 0x40) { addr = v & 0x3f; cg = true; }
  else if (v == 2) { addr = 0; cg = false; }
  else if (v == 1) { memset(ram, ' ', sizeof ram); addr = 0; cg = false; }
}
