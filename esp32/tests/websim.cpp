// The whole firmware on a simulated board with a simulated cook, serving its real web page on this PC.
//   websim <settings file> <port, or 0 for any> [times faster than real]
// Reads commands from standard input, one on each line: see command() below.
#include "board.h"
#include "notify.h"
#include "web.h"
#include "wifi_setup.h"
#include <WiFi.h>
#include <iostream>
#include <poll.h>
#include <thread>
#include <unistd.h>
extern int httpPort;

static double temps[4] = {70, 40, -999, -999}; static bool held[4];
static long skip;

static void cook(double s) { // the pit heats with the air it gets, and the food follows the pit
  const double air = board.blowerOn ? board.vBlower / 11.2 : 0;
  if (!held[0]) temps[0] += ((70 + air * 500) - temps[0]) * s / 1800;
  for (int i = 1; i < 4; ++i) if (!held[i] && temps[i] > -400) temps[i] += (temps[0] - temps[i]) * s / 12000;
  for (int i = 0; i < 4; ++i) plug(i, temps[i]);
}
static void command(const std::string &line) {
  char what[20] = "", rest[200] = ""; sscanf(line.c_str(), "%19s %199[^\n]", what, rest); const std::string w = what; int i = 0; double v = 0;
  if (w == "temp" && sscanf(rest, "%d %lf", &i, &v) == 2) { temps[i & 3] = v; held[i & 3] = true; plug(i & 3, v); } // stays there. -999 unplugs it
  else if (w == "free") held[atoi(rest) & 3] = false;
  else if (w == "skip") skip = atol(rest); // seconds, as fast as possible
  else if (w == "rows") { // that many, as if the last one was logged now
    controlLock(); WebRow r = webRow(webRowEnd() - 1); const int n = atoi(rest), from = r.time; for (i = 1; i <= n; ++i) { r.time = from - (n - i) * WEB_ROW_SECS; r.temp[1] = i; webRowAdd(r); } controlUnlock();
  }
  else if (w == "press") { const std::string b = rest; press(b == "left" ? PIN_BTN_LEFT : b == "right" ? PIN_BTN_RIGHT : b == "up" ? PIN_BTN_UP : PIN_BTN_DOWN); }
  else if (w == "serial") Serial.in += std::string(rest) + "\n";
  else if (w == "network") { for (auto &n : WiFi.around) n.up = atoi(rest); if (!atoi(rest)) WiFi.disconnect(); }
  else if (w == "phones") WiFi.phones = atoi(rest);
  else if (w == "state") printf("STATE %s|%s|out %d|blocked %d|set %d|ap %s %s %d|begins %d|blower %d\n", screen.row(0).c_str(), screen.row(1).c_str(), pid.getPidOutput(), safetyBlocksOutput(), pid.getSetPoint(), WiFi.apName.c_str(), WiFi.apPass.c_str(), WiFi.apChannel, WiFi.begins, board.blowerOn);
  else { printf("UNKNOWN %s\n", what); return; }
  if (w != "skip") puts("DONE"); // skip says so when it has finished
  fflush(stdout);
}
static void step() {
  run(1); webDoWork(); webServerDoWork();
  if (fakeMillis % 100 == 0) { const unsigned long t = fakeMillis; clockTicks = true; wifiDoWork(); clockTicks = false; fakeMillis = t; cook(0.1); }
}
int main(int argc, char **argv) {
  prefsFile = argv[1]; httpPort = atoi(argv[2]) ? atoi(argv[2]) : -1; const double speed = argc > 3 ? atof(argv[3]) : 1;
  Serial.keep = false; powerUp(); hmcoreSetup(); webSetup(); webServerSetup(); controlStart(); wifiStart(); webServerStart(); cook(0);
  std::thread([] { webThread = true; for (;; usleep(20000)) notifyWork(); }).detach();
  auto last = std::chrono::steady_clock::now(); double owed = 0;
  for (;;) {
    pollfd p = {0, POLLIN, 0}; static std::string in;
    if (!skip && poll(&p, 1, 0) > 0) { char b[512]; const ssize_t n = read(0, b, sizeof b); if (n <= 0) _Exit(0); in.append(b, n); }
    for (size_t e; !skip && (e = in.find('\n')) != std::string::npos;) { const std::string line = in.substr(0, e); in.erase(0, e + 1); command(line); }
    if (skip) { for (int i = 0; i < 1000; ++i) step(); if (!--skip) { puts("DONE"); fflush(stdout); } last = std::chrono::steady_clock::now(); continue; }
    const auto now = std::chrono::steady_clock::now(); owed = min(owed + std::chrono::duration<double, std::milli>(now - last).count() * speed, 1000.); last = now;
    for (; owed >= 1; --owed) step();
    std::this_thread::sleep_for(std::chrono::microseconds(500));
  }
}
