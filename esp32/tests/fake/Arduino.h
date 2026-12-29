// Just enough of the Arduino API to run HeaterMeter on a PC, with a clock the test controls.
#pragma once
#include <stdint.h>
#include <stddef.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <math.h>
#include <string>
#include <algorithm>
#include "pgmspace.h"
using std::min; using std::max;
typedef bool boolean;
#define HIGH 1
#define LOW 0
#define INPUT 0
#define OUTPUT 1
#define INPUT_PULLUP 2
#define DEC 10
#define F(s) (s)
#define bit(b) (1UL << (b))
#define constrain(v, lo, hi) ((v) < (lo) ? (lo) : ((v) > (hi) ? (hi) : (v)))
extern unsigned long fakeMillis;
inline unsigned long millis() { return fakeMillis; }
extern bool clockStopped; // startup delays differ between the two builds, so compare.cpp stops the clock
inline void delay(unsigned long ms) { if (!clockStopped) fakeMillis += ms; }
inline void delayMicroseconds(unsigned) {}
void pinMode(int, int);
int digitalRead(int);
bool ledcAttach(uint8_t, uint32_t, uint8_t);
bool ledcWrite(uint8_t, uint32_t);

class Print {
public:
  virtual ~Print() {}
  virtual size_t write(uint8_t c) = 0;
  size_t write(const char *s) { return write((const uint8_t *)s, strlen(s)); }
  size_t write(const char *s, size_t n) { return write((const uint8_t *)s, n); }
  virtual size_t write(const uint8_t *s, size_t n) { for (size_t i = 0; i < n; ++i) write(s[i]); return n; }
  size_t print(const char *s) { return write(s); }
  size_t print(char c) { return write((uint8_t)c); }
  size_t print(int v, int = DEC) { return fmt("%d", v); }
  size_t print(unsigned v, int = DEC) { return fmt("%u", v); }
  size_t print(double v, int digits = 2) { char b[64]; snprintf(b, sizeof b, "%.*f", digits, v); return write(b); }
  size_t println(char c) { return print(c) + write("\r\n"); }
  size_t println() { return write("\r\n"); }
private:
  template <class T> size_t fmt(const char *f, T v) { char b[16]; snprintf(b, sizeof b, f, v); return write(b); }
};

class FakeSerial : public Print {
public:
  std::string in, out;
  void begin(unsigned long) {}
  int available() { return in.size(); }
  int read() { int c = (uint8_t)in[0]; in.erase(0, 1); return c; }
  using Print::write;
  size_t write(uint8_t c) override { out += (char)c; return 1; }
};
extern FakeSerial Serial;
struct FakeEsp { void restart() { exit(0); } };
extern FakeEsp ESP;
