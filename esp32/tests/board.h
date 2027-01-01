// A simulated HeaterMeter board, blower, servo and damper cable for the tests.
#pragma once
#include "hmcore.h"
#include "econfig.h"
#include "outputs.h"
#include "safety.h"
#include <Wire.h>
#include <Preferences.h>
extern int pinLevel[64], pinOut[64]; extern uint32_t buzzerDuty, buzzerHz, ledcDuty[64], ledcHz[64], ledcBits[64]; extern double analogMv[64]; extern int enabledAtBoot; extern void (*isr[64])();
static int passed, failed;
#define CHECK(c) do { if (c) ++passed; else { ++failed; printf("FAILED line %d: %s  [%s|%s] pit %.1f%c, %.1fV %.2fA\n", __LINE__, #c, screen.row(0).c_str(), screen.row(1).c_str(), pid.Probes[0]->Temperature, pid.Probes[0]->getTempStatus(), board.vBlower, board.amps()); } } while (0)

struct Board {
  // What is connected
  double blowerAmps = 0.5;   // at 11.2V and full speed
  bool blower = true, tach = false, jammed = false, servo = true, servoJammed = false;
  bool shortBlowerGnd = false, shortBlowerServo = false; double outside = 0; // volts on pin 5 from elsewhere
  double rail = 15, railOhms = 0.1;
  bool currentSensor = true; double servoIdle = 0.01;
  int blowerFuseFaults = 0, servoFuseFaults = 0; // trip this many times, 100ms after turning on
  // State
  double raw = 11.4, vBlower = 0, speed = 0, servoPos = 0, iBlower = 0, iServo = 0;
  bool blowerOn = false, servoOn = false, beatWas = false;
  unsigned long lastBeat = 0, blowerAt = 0, servoAt = 0, blowerOffAt = 0, servoOffAt = 0; double tachPhase = 0;
  // Things that must never happen
  int starts = 0, servoStarts = 0, hotStarts = 0, quickRestarts = 0, tooHigh = 0, servoUnderLoad = 0, longGaps = 0, noPulses = 0, ringing = 0;
  unsigned long longestBeat = 0; double peakAmps = 0, peakVolts = 0;
  bool frozen = false;

  double amps() const { return iBlower + iServo; }
  static bool enabled(int pin) { return pinOut[pin]; }
  double setting() const { return 11.43 - 6.63 * ledcDuty[PIN_BLOWER_VOLTS] / (1 << ledcBits[PIN_BLOWER_VOLTS]); }

  void step() { // 1ms
    if (pinOut[PIN_HEARTBEAT] && !beatWas) { if (lastBeat && !frozen) longestBeat = max(longestBeat, fakeMillis - lastBeat); lastBeat = fakeMillis; }
    beatWas = pinOut[PIN_HEARTBEAT];
    const bool armed = lastBeat && fakeMillis - lastBeat < 330;
    bool on = armed && enabled(PIN_BLOWER_EN);
    if (on && !blowerOn) {
      ++starts; if (setting() > 4.9) ++hotStarts; if (blowerOffAt && fakeMillis - blowerOffAt < 100) ++quickRestarts; blowerAt = fakeMillis;
    }
    if (!on && blowerOn) blowerOffAt = fakeMillis;
    blowerOn = on;
    bool son = armed && enabled(PIN_SERVO_EN);
    if (son && !servoOn) { ++servoStarts; if (servoOffAt && fakeMillis - servoOffAt < 100) ++quickRestarts; if (!ledcDuty[PIN_SERVO]) ++noPulses; servoAt = fakeMillis; }
    if (!son && servoOn) servoOffAt = fakeMillis;
    servoOn = son;

    // Supply, blower and cable
    const double want = min(setting(), (rail - railOhms * amps() - 0.5) * 0.9);
    if (setting() > 11.21 && blowerOn) ++tooHigh;
    raw += want > raw ? (want - raw) / 5 : (want - raw) / (blowerOn && blower ? 20 : 3000);
    double v = blowerOn ? raw : 0;
    if (shortBlowerServo) v = max(v, servoOn ? 4.6 : 0.);
    v = max(v, outside);
    double load = 0;
    if (blower) {
      const double x = vBlower / 11.2, goal = jammed ? 0 : x;
      speed += (goal - speed) / 800;
      load = blowerOn ? blowerAmps * x * (jammed ? 0.6 : speed * speed + 1.3 * max(0., x - speed)) : 0;
    }
    if (shortBlowerGnd && blowerOn) { v = 0.3; load = 1.7; }
    vBlower = max(v, speed > 0.05 && blower ? speed * 1.0 : 0.); iBlower = load;
    if (tach && !jammed && blower) { tachPhase += speed * 133 / 1000; if (tachPhase >= 1) { tachPhase -= 1; if (isr[PIN_TACH]) isr[PIN_TACH](); } }

    // Servo
    const double us = ledcDuty[PIN_SERVO] * 20000.0 / (1 << ledcBits[PIN_SERVO]);
    iServo = 0;
    if (servo && servoOn) {
      iServo = servoIdle;
      if (us > 400) {
        if (servoPos == 0) servoPos = us;
        const double gap = us - servoPos; const bool moving = fabs(gap) > 4;
        if (moving) { iServo = 0.5; if (!servoJammed) servoPos += max(-2., min(2., gap)); if (iBlower * vBlower > 10) ++servoUnderLoad; }
        if (servoJammed) iServo = 1.45;
      }
    }

    // Fuses
    fuse(blowerOn && blowerFuseFaults > 0 && fakeMillis - blowerAt > 100, blowerFuseFaults, PIN_BLOWER_FAULT);
    fuse(servoOn && servoFuseFaults > 0 && fakeMillis - servoAt > 100, servoFuseFaults, PIN_SERVO_FAULT);

    peakAmps = max(peakAmps, amps()); peakVolts = max(peakVolts, blowerOn ? vBlower : 0);
    ads2.volts[3] = currentSensor ? amps() * 0.05 : 0;
    analogMv[PIN_BLOWER_SENSE] = vBlower * 1000 / 4.9;
    analogMv[PIN_RAIL_SENSE] = (rail - railOhms * amps()) * 1000 / 7.2;
  }
  void fuse(bool trip, int &left, int pin) {
    if (pinLevel[pin] == LOW) { pinLevel[pin] = HIGH; return; } // the signal lasts 1ms here
    if (trip) { --left; pinLevel[pin] = LOW; if (isr[pin]) isr[pin](); }
  }
};
static Board board;

static unsigned long stallControl = fakeMillis; // a stuck control loop, until this time
static void run(unsigned long ms) {
  while (ms--) {
    ++fakeMillis; board.step();
    if ((int32_t)(stallControl - fakeMillis) > 0) continue;
    hmcoreCommands(); if (fakeMillis % 5 == 0) hmcoreControl(); hmcoreUi();
  }
}
static double supply = 3.3;
static double divider(double r, double pull) { return supply * r / (r + pull); }
static void plug(int probe, double f) { // f < -400 means unplugged
  double r = 1e12;
  if (f > -400) {
    double k = (f - 32) / 1.8 + 273.15, lo = 0, hi = 20;
    for (int i = 0; i < 60; ++i) { double x = (lo + hi) / 2, inv = 7.3431401e-4 + 2.1574370e-4 * x + 9.5156860e-8 * x * x * x; (inv < 1 / k ? lo : hi) = x; }
    r = exp(lo);
  }
  r = 1 / (1 / r + 1 / 6e6); // the ADS1115 input loads the divider
  (probe == 3 ? ads2.volts[2] : ads.volts[probe]) = divider(r, 10000);
}
static void setSupply(double v) { for (double &x : ads.volts) x *= v / supply; ads2.volts[2] *= v / supply; analogMv[PIN_SOCKET_TEMP] *= v / supply; supply = v; }
static void press(int pin, int ms = 100) { // with contact bounce
  for (int i = 0; i < 5; ++i) { pinLevel[pin] ^= 1; run(1); } pinLevel[pin] = LOW; run(ms);
  for (int i = 0; i < 5; ++i) { pinLevel[pin] ^= 1; run(1); } pinLevel[pin] = HIGH; run(350);
}
static void send(const std::string &s) { Serial.in += s + "\n"; run(100); }
static bool shows(const char *s) { return (screen.row(0) + "|" + screen.row(1)).find(s) != std::string::npos; }
static void powerUp() { for (int i = 0; i < 4; ++i) plug(i, -999); ads2.volts[0] = 0.2; ads2.volts[1] = 0; analogMv[PIN_SOCKET_TEMP] = divider(10000, 32400) * 1000; }
// The rules that hold whatever goes wrong
static void checkAlways() {
  CHECK(board.hotStarts == 0); CHECK(board.quickRestarts == 0); CHECK(board.tooHigh == 0); CHECK(board.servoUnderLoad == 0); CHECK(board.noPulses == 0);
  CHECK(board.longestBeat <= 100); CHECK(ledcHz[PIN_BLOWER_VOLTS] >= 20000); CHECK(ledcHz[PIN_SERVO] == 50);
  CHECK(pinOut[PIN_FAN_PWM] == LOW); CHECK(enabledAtBoot == 0);
}
