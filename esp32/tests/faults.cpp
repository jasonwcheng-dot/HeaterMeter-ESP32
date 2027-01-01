// Runs the firmware against a simulated board with one thing wrong at a time.
#include "board.h"
#include <esp_system.h>
#include <functional>
#include <map>
extern esp_reset_reason_t resetReason;

static void boot() { powerUp(); hmcoreSetup(); run(200); }
static void cookAt(double pit, int set = 225) { boot(); plug(0, pit); run(100); send("/set?sp=" + std::to_string(set) + "F"); run(15000); } // pit cold, so the output is 100%
static bool beeps() { for (int i = 0; i < 1500; ++i) { run(1); if (buzzerDuty) return true; } return false; }
static unsigned long until(std::function<bool()> f, unsigned long limit) { unsigned long t = fakeMillis; while (!f() && fakeMillis - t < limit) run(1); return fakeMillis - t; }
static bool off() { return !Board::enabled(PIN_BLOWER_EN); }
static bool closed() { return board.servoPos > 0 && fabs(board.servoPos - 1000) < 6; }

static std::map<std::string, std::function<void()>> tests = {
  {"start", [] {
    boot(); run(5000); CHECK(off()); CHECK(board.starts == 0); CHECK(closed()); CHECK(!safetyIsSounding()); CHECK(shows("No Pit Probe"));
    plug(0, 100); run(8000); CHECK(off()); // 10 good seconds first
    run(8000); CHECK(!off()); CHECK(board.starts == 1); CHECK(fabs(board.vBlower - 11.2) < 0.15); CHECK(fabs(board.servoPos - 2000) < 6); CHECK(!safetyIsSounding());
    printf("  full speed %.2fV, peak %.2fA, servo %.0fus, beat every %lums\n", board.vBlower, board.peakAmps, board.servoPos, board.longestBeat);
    send("/set?sp=-50"); run(4000); CHECK(fabs(board.vBlower - 8.1) < 0.15); CHECK(fabs(board.servoPos - 1500) < 6);
    send("/set?sp=-1"); run(4000); CHECK(fabs(board.vBlower - 5.06) < 0.15); send("/set?sp=-0"); run(4000); CHECK(off()); run(8000); CHECK(closed()); // the v4.3 saves up small moves for 10 seconds
    // Below the minimum speed: on for 3 of 10 seconds, restarting each time from the lowest voltage
    send("/set?fn=30"); send("/set?sp=-9"); int s0 = board.starts; unsigned long on = 0; for (int i = 0; i < 40000; ++i) { run(1); on += board.blowerOn; }
    printf("  10-second cycling: %d starts, on %.0f%% of the time\n", board.starts - s0, on / 400.); CHECK(board.starts - s0 == 4); CHECK(on > 11000 && on < 13500);
    // An inverted fan setting from an old installation must not run the blower at 0%
    send("/set?fn=0,100,100,200,17"); send("/set?sp=-0"); run(5000); CHECK(off()); CHECK(pid.getFanPct() == 0);
    // Turning the unit off closes the damper, then cuts the servo's power
    send("/set?fn=0,100,100,200,16"); send("/set?sp=-100"); run(5000); CHECK(!off()); send("/set?sp=O"); run(6000); CHECK(off()); CHECK(closed()); CHECK(!board.servoOn); CHECK(!safetyIsSounding());
    send("/set?sp=225F"); run(5000); CHECK(!off()); CHECK(board.servoOn); } },
  {"offsoon", [] { // off with the servo long at rest: it must still close before its power goes
    cookAt(100); run(30000); CHECK(fabs(board.servoPos - 2000) < 6); for (int i = 0; i < 6; ++i) { send("/set?sp=O"); run(5000); CHECK(closed()); CHECK(!board.servoOn); send("/set?sp=225F"); run(5000 + i * 700); CHECK(fabs(board.servoPos - 2000) < 6); } } },
  {"probe", [] {
    cookAt(100); CHECK(!off()); plug(0, -999); unsigned long t = until(off, 5000); CHECK(t <= 2000); run(3000); CHECK(closed()); CHECK(beeps()); CHECK(shows("NO PIT PROBE")); printf("  off %lums after the probe is unplugged\n", t);
    press(PIN_BTN_UP); CHECK(!safetyIsSounding()); run(290000); CHECK(!safetyIsSounding()); CHECK(off()); run(15000); CHECK(beeps()); // again after 5 minutes
    plug(0, 100); run(7000); CHECK(off()); run(8000); CHECK(!off()); CHECK(!safetyIsSounding());
    // Manual mode too, and it keeps its setting
    send("/set?sp=-60"); run(5000); CHECK(!off()); plug(0, -999); CHECK(until(off, 5000) <= 2000); run(3000); CHECK(closed()); CHECK(pid.getPidOutput() == 60); plug(0, 100); run(15000); CHECK(!off()); CHECK(fabs(board.vBlower - 8.72) < 0.15);
    // A short, a dead converter and a raw reading mode are no temperature either
    ads.volts[0] = 0; CHECK(until(off, 5000) <= 2000); plug(0, 100); run(15000); CHECK(!off()); ads.present = false; CHECK(until(off, 5000) <= 2000); ads.present = true; run(16000); CHECK(!off()); send("/set?sp=A"); CHECK(until(off, 5000) <= 2000); } },
  {"noprobe", [] { boot(); run(115000); CHECK(!safetyIsSounding()); run(10000); CHECK(beeps()); CHECK(off()); } },
  {"hot", [] {
    cookAt(500, 520); CHECK(!off()); plug(0, 556); unsigned long t = until(off, 10000); CHECK(t <= 5000); run(3000); CHECK(closed()); CHECK(beeps()); CHECK(shows("PIT IS TOO HOT"));
    press(PIN_BTN_UP); run(2000); CHECK(off()); CHECK(!safetyIsSounding()); CHECK(safetyHasFault(FAULT_OVER_TEMP)); plug(0, 500); run(20000); CHECK(off()); CHECK(beeps()); // cool enough, so it asks for a button
    press(PIN_BTN_UP); run(5000); CHECK(!off());
    send("/set?ot=300"); CHECK(pid.getSetPoint() == 272 || pid.getSetPoint() == 273); plug(0, 310); run(6000); CHECK(off()); run(3000); } },
  {"hot2", [] { resetReason = ESP_RST_POWERON; boot(); CHECK(safetyHasFault(FAULT_OVER_TEMP)); plug(0, 200); run(30000); CHECK(off()); CHECK(beeps()); press(PIN_BTN_UP); run(3000); CHECK(!off()); CHECK(pid.getSetPoint() <= 300); } },
  {"fireout", [] {
    cookAt(100); run(1170000); CHECK(!off()); run(40000); CHECK(off()); CHECK(closed()); CHECK(beeps()); CHECK(shows("PIT NOT HEATING"));
    press(PIN_BTN_UP); run(5000); CHECK(!off()); } },
  {"slowfire", [] { boot(); plug(0, 100); for (int i = 0; i < 80; ++i) { plug(0, 100 + i * 1.2); run(60000); } CHECK(!off()); CHECK(board.starts <= 1); CHECK(!safetyIsSounding()); } },
  {"atmost", [] { // a hot pit that can't reach its set temperature: ask, then stop if nobody answers
    cookAt(380, 400); send("/set?pidp=10"); run(1230000); CHECK(!off()); CHECK(beeps()); CHECK(shows("PIT NOT HEATING")); press(PIN_BTN_UP); CHECK(!safetyIsSounding()); run(3600000); CHECK(!off()); CHECK(!safetyIsSounding());
    send("/set?sp=401F"); run(1230000); CHECK(beeps()); run(590000); CHECK(off()); } },
  {"fellout", [] {
    cookAt(225); send("/set?sp=-50"); run(120000); CHECK(!off()); plug(0, 80); run(590000); CHECK(!safetyIsSounding()); run(30000); CHECK(beeps()); CHECK(off()); CHECK(shows("PIT TEMP DROPPED")); } },
  {"lid", [] { // an open lid recovers, with no warning
    cookAt(224); plug(0, 226); run(5000); for (int i = 0; i < 20; ++i) { plug(0, 226 - i * 5); run(2000); } CHECK(pid.isLidOpen()); CHECK(off()); CHECK(closed()); for (int i = 0; i < 100; ++i) { plug(0, 130 + i); run(6000); } CHECK(!safetyIsSounding()); CHECK(!safetyBlocksOutput()); } },
  {"resume", [] { cookAt(224); plug(0, 226); run(5000); plug(0, 222); run(10000); } },
  {"resume2", [] { boot(); CHECK(pid.getSetPoint() == 225); plug(0, 190); run(15000); CHECK(!off()); CHECK(!safetyIsSounding()); } }, // 1 minute without power
  {"resume3", [] { boot(); plug(0, 226); run(20000); plug(0, 222); run(3000); } },
  {"resume4", [] { boot(); plug(0, 160); run(15000); CHECK(off()); CHECK(beeps()); CHECK(shows("PIT HAS COOLED")); press(PIN_BTN_UP); run(3000); CHECK(!off()); run(3000); } },
  {"resume5", [] { boot(); plug(0, 90); run(15000); CHECK(!off()); } }, // not reached yet in this cook
  {"crash", [] {
    extern SafetyCrashLog safetyCrashLog; auto crashesAt = [](uint32_t clock, uint32_t a, uint32_t b) { safetyCrashLog = {0x484d4352, clock, {a, b, 0}, 0}; safetyCrashLog.check = ~(0x484d4352 ^ (clock * 31) ^ (a * 37) ^ (b * 41)); };
    resetReason = ESP_RST_TASK_WDT; crashesAt(1000, 900, 300); boot(); CHECK(!safetyHasFault(FAULT_CRASHES)); plug(0, 100); run(15000); CHECK(!off()); // the oldest was over 10 minutes ago
    extern bool isOutput[64]; isOutput[PIN_BLOWER_EN] = isOutput[PIN_SERVO_EN] = false; crashesAt(1000, 900, 401); hmcoreSetup(); // the pins are still high from before
    CHECK(off()); run(20000); CHECK(safetyHasFault(FAULT_CRASHES)); CHECK(off()); CHECK(closed()); CHECK(beeps()); CHECK(shows("KEPT RESTARTING")); } },
  {"crash2", [] { boot(); plug(0, 100); run(15000); CHECK(off()); CHECK(safetyHasFault(FAULT_CRASHES)); press(PIN_BTN_UP); run(3000); CHECK(!off()); } }, // a power cut doesn't clear it
  {"freeze", [] {
    cookAt(100); CHECK(!off()); board.frozen = true; stallControl = fakeMillis + 3000; run(450); CHECK(!board.blowerOn); CHECK(!board.servoOn); run(2551); int s = board.starts; run(100); CHECK(!board.blowerOn); CHECK(off()); run(1500); CHECK(board.starts == s); run(13000); CHECK(board.blowerOn); // the readings went stale too, so 10 good seconds first
    for (int ms : {120, 200, 300, 400, 1000}) { stallControl = fakeMillis + ms; run(ms + 13000); CHECK(board.blowerOn); } CHECK(!safetyIsSounding()); } },
  {"slowscreen", [] { cookAt(100); screen.present = false; run(10000); CHECK(!off()); CHECK(board.starts == 1); } },
  {"blowerfuse", [] {
    board.blowerFuseFaults = 2; cookAt(100); run(10000); CHECK(!off()); CHECK(!safetyIsSounding()); CHECK(board.starts == 3); // recovers by itself
    run(70000); board.blowerFuseFaults = 99; run(30000); CHECK(off()); CHECK(beeps()); CHECK(shows("BLOWER FAULT")); CHECK(board.starts == 6); CHECK(board.servoOn); run(60000); CHECK(board.starts == 6);
    board.blowerFuseFaults = 0; press(PIN_BTN_UP); run(5000); CHECK(!off()); } },
  {"servofuse", [] {
    board.servoFuseFaults = 99; cookAt(100); run(30000); CHECK(!board.servoOn); CHECK(board.servoStarts == 4); CHECK(beeps()); CHECK(shows("DAMPER FAULT")); CHECK(!off()); // the blower carries on
    board.servoFuseFaults = 0; press(PIN_BTN_UP); run(6000); CHECK(board.servoOn); CHECK(!safetyIsSounding()); } },
  {"shortground", [] { cookAt(100); board.shortBlowerGnd = true; unsigned long t = until(off, 3000); CHECK(t < 400); run(40000); CHECK(off()); CHECK(beeps()); CHECK(shows("BLOWER FAULT")); CHECK(board.starts == 4); } },
  {"shortservo", [] { board.shortBlowerServo = true; cookAt(100); run(30000); CHECK(!board.servoOn); CHECK(beeps()); CHECK(shows("DAMPER FAULT")); } },
  {"outside", [] { board.outside = 9; cookAt(100); CHECK(off()); CHECK(!board.servoOn); CHECK(board.starts == 0); CHECK(beeps()); CHECK(shows("CABLE FAULT")); board.outside = 0; run(8000); CHECK(!off()); CHECK(board.servoOn); CHECK(!safetyIsSounding()); } },
  {"jammedservo", [] { board.servoJammed = true; boot(); plug(0, 100); unsigned long t0 = until([] { return board.servoOn; }, 9000); CHECK(t0 < 9000); CHECK(until([] { return !board.servoOn; }, 3000) <= 1000); run(30000); CHECK(!board.servoOn); CHECK(shows("DAMPER FAULT")); } },
  {"bigblower", [] { // 1.5A: short bursts only, 1.2A on average, and the servo still gets its turn
    board.blowerAmps = 1.5; cookAt(100); double most = board.peakAmps; CHECK(fabs(board.servoPos - 2000) < 6); run(120000); double sum = 0; for (int i = 0; i < 60000; ++i) { run(1); sum += board.amps(); }
    printf("  1.5A blower: peak %.2fA, then %.2fA on average at %.1fV\n", most, sum / 60000, board.vBlower); CHECK(sum / 60000 <= 1.22); CHECK(sum / 60000 > 1.0); CHECK(!safetyIsSounding()); CHECK(board.starts == 1);
    for (int i = 0; i < 5; ++i) { send("/set?sp=-60"); run(3000); CHECK(fabs(board.servoPos - 1600) < 6); send("/set?sp=-100"); run(5000); CHECK(fabs(board.servoPos - 2000) < 6); } } },
  {"hugeblower", [] { board.blowerAmps = 2.2; cookAt(100); run(60000); printf("  2.2A blower: %d starts, %.2fA at %.1fV\n", board.starts, board.amps(), board.vBlower); CHECK(board.amps() < 1.4); } },
  {"sensor", [] { cookAt(100); ads2.present = false; CHECK(until([] { return !board.servoOn; }, 3000) <= 1000); run(6000); CHECK(beeps()); CHECK(shows("CURRENT SENSOR")); CHECK(!off()); CHECK(board.vBlower < 8.2); ads2.present = true; run(8000); CHECK(board.servoOn); CHECK(!safetyIsSounding()); CHECK(board.vBlower > 11); } },
  {"charger", [] { board.rail = 5; cookAt(100); CHECK(off()); CHECK(board.starts == 0); CHECK(beeps()); CHECK(shows("CHARGER TOO WEAK")); CHECK(board.servoOn); board.rail = 15; run(4000); CHECK(!off()); CHECK(!safetyIsSounding()); } },
  {"weakcharger", [] { board.blowerAmps = 1.1; board.rail = 14.5; board.railOhms = 2.2; cookAt(100); run(60000); printf("  weak charger: %.1fV, blower %.1fV, %d starts\n", board.rail - board.railOhms * board.amps(), board.vBlower, board.starts); CHECK(!off()); CHECK(board.starts == 1); CHECK(board.rail - board.railOhms * board.amps() > 12.6);
    board.rail = 12.5; run(40000); CHECK(off()); CHECK(beeps()); CHECK(shows("CHARGER TOO WEAK")); } },
  {"unplugged", [] { cookAt(100); run(10000); CHECK(!safetyIsSounding()); board.blower = false; unsigned long t = until(safetyIsSounding, 20000); CHECK(t < 9000); CHECK(shows("NO BLOWER FOUND")); CHECK(board.servoOn); printf("  unplugged blower noticed after %.1fs\n", t / 1000.);
    press(PIN_BTN_UP); run(400000); CHECK(!safetyHasFault(FAULT_NO_BLOWER)); board.blower = true; run(5000); board.blower = false; run(10000); CHECK(safetyHasFault(FAULT_NO_BLOWER)); } },
  {"stuck", [] { board.tach = true; cookAt(100); run(10000); CHECK(outputsBlowerRpm() > 3000); CHECK(!safetyIsSounding()); board.jammed = true; unsigned long t = until(safetyIsSounding, 20000); CHECK(t < 10000); CHECK(shows("BLOWER IS STUCK")); board.jammed = false; run(6000); CHECK(!safetyIsSounding()); } },
  {"thermocouple", [] {
    boot(); send("/set?pc0,,,,,3"); run(3000); CHECK(pid.Probes[0]->getProbeType() == PROBETYPE_TC_ANALOG); CHECK(!pid.Probes[0]->hasTemperature()); CHECK(off());
    // NIST table values for type K, in mV at 0, 25, 100, 200, 300 and 450C
    const double table[][2] = {{0, 0}, {25, 1.000}, {100, 4.096}, {200, 8.138}, {300, 12.209}, {450, 18.516}}; const double offset = 0.15;
    send("/set?ot=800");
    for (int pass = 0; pass < 2; ++pass) { // before and after the one-time zero
      for (double socket : {25., 50.}) for (auto &t : table) {
        const double cj = socket == 25 ? 1.000 : 2.023; analogMv[PIN_SOCKET_TEMP] = divider(socket == 25 ? 10000 : 3603, 32400) * 1000;
        ads2.volts[0] = 1.2 + ((t[1] - cj) * (1 - 0.0062) + offset) / 1000; ads2.volts[1] = 1.2; run(3000); double c = (pid.Probes[0]->Temperature - 32) / 1.8;
        if (pass) { printf("  thermocouple at %3.0fC, socket %2.0fC: reads %.1fC\n", t[0], socket, c); CHECK(fabs(c - t[0]) < 0.6); } else CHECK(fabs(c - t[0]) > 2);
      }
      if (!pass) { ads2.volts[0] = 1.205; run(1000); send("/set?tz=1"); CHECK(safetyThermocoupleZero() == 0); ads2.volts[0] = 1.2 + offset / 1000; run(2000); send("/set?tz=1"); CHECK(fabs(safetyThermocoupleZero() - 19.2) < 0.3); }
    }
    press(PIN_BTN_UP); CHECK(safetyHasFault(FAULT_OVER_TEMP)); ads2.volts[0] = 1.2 + 4.2 / 1000; send("/set?sp=350F"); run(15000); CHECK(off()); press(PIN_BTN_UP); send("/set?sf=1"); run(4000); CHECK(!off()); ads2.volts[0] = 1.4; CHECK(until(off, 5000) <= 2000); ads2.volts[0] = 1.2042; run(15000); CHECK(!off()); // unplugged
    const double mv = analogMv[PIN_SOCKET_TEMP]; for (double bad : {0., 3300.}) { analogMv[PIN_SOCKET_TEMP] = bad; CHECK(until(off, 5000) <= 2000); analogMv[PIN_SOCKET_TEMP] = mv; run(15000); CHECK(!off()); }
    run(3000); } },
  {"ceiling", [] { // settings that would hold the damper open
    cookAt(100); send("/set?fn=,,,,,,,0"); run(5000); plug(0, -999); run(5000); CHECK(closed()); CHECK(pid.getServoActiveCeil() == 1); } },
  {"latch", [] { cookAt(500, 520); plug(0, 560); until([] { return safetyHasFault(FAULT_OVER_TEMP); }, 9000); run(20); } }, // the power goes out at once
  {"latch2", [] { boot(); plug(0, 300); run(20000); CHECK(off()); CHECK(shows("PIT IS TOO HOT")); } },
  {"busyflash", [] { cookAt(100); int w = prefsWrites; for (int i = 0; i < 30; ++i) { send("/set?po=," + std::to_string(i % 2)); run(900); } CHECK(prefsWrites >= w + 2); CHECK(prefsWrites <= w + 4); } },
  {"offserial", [] { cookAt(100); send("/set?sp=O"); run(6000); } },
  {"offserial2", [] { boot(); plug(0, 70); run(30000); CHECK(pid.isDisabled()); CHECK(off()); CHECK(shows("[Off]")); } },
  {"pitdisabled", [] { cookAt(200); plug(1, 40); CHECK(!off()); send("/set?pc0,,,,,0"); CHECK(until(off, 3000) <= 2000); run(20000); CHECK(off()); CHECK(beeps()); CHECK(shows("NO PIT PROBE")); send("/set?pc0,,,,,1"); run(5000); CHECK(off()); run(8000); CHECK(!off()); } },
  {"turndown", [] { // set temperature lowered, with the lid opened by hand to cool the pit
    cookAt(495, 500); plug(0, 501); run(60000); send("/set?sp=225F"); for (int i = 0; i < 60; ++i) { plug(0, 501 - 4.4 * i); run(2000); } plug(0, 232); run(900000); CHECK(!safetyBlocksOutput()); CHECK(!safetyIsSounding()); } },
  {"lidlong", [] { cookAt(224); plug(0, 226); run(90000); for (int i = 0; i < 30; ++i) { plug(0, 226 - 4 * i); run(2000); } run(240000); for (int i = 0; i < 100; ++i) { plug(0, 110 + i); run(10000); CHECK(!safetyBlocksOutput()); } CHECK(!off()); } },
  {"units", [] {
    cookAt(300, 500); send("/set?sp=C"); CHECK(pid.getSetPoint() == 260); run(3000); CHECK(!off()); send("/set?sp=F"); CHECK(pid.getSetPoint() == 500); send("/set?sp=-30"); send("/set?sp=C"); CHECK(pid.isManualOutputMode() && pid.getPidOutput() == 30); send("/set?sp=300C"); CHECK(pid.getSetPoint() == 273); send("/set?sp=F"); CHECK(pid.getSetPoint() == 523); run(3000); } },
  {"units2", [] { boot(); CHECK(pid.getSetPoint() == 523 && pid.getUnits() == 'F'); } },
  {"checkedcold", [] { cookAt(100); run(1230000); CHECK(off()); press(PIN_BTN_UP); CHECK(until(off, 1800000) < 1500000); CHECK(until(off, 2000000) < 1300000); } },
  {"tachblip", [] { board.tach = true; cookAt(100); run(10000); board.jammed = true; bool s = false; for (int i = 0; i < 6; ++i) { run(4000); isr[PIN_TACH](); s |= safetyIsSounding(); } CHECK(s); } },
  {"swinging", [] { // a probe that fell out, in gusty wind
    for (double swing : {4., 8.}) { static int pass = 0; if (!pass++) cookAt(225); else { press(PIN_BTN_UP); plug(0, 226); run(200000); } plug(0, 226); run(60000); int min10 = 0; for (; min10 < 720 && !safetyBlocksOutput(); ++min10) { plug(0, 80 + swing * sin(min10 * 10 / 240. * 6.283)); run(10000); } printf("  probe swinging by %.0fF: stopped after %d minutes\n", swing, min10 / 6); CHECK(min10 < 300); CHECK(off()); } } },
  {"dips", [] { // fresh charcoal: the pit dips, then recovers slowly at full output
    const double cases[][4] = {{215, 190, 12, 1}, {215, 190, 12, 2}, {215, 195, 8, 1}, {215, 180, 15, 3}, {60, 45, 10, 1}}; // from, to, minutes, then F per minute
    cookAt(215); for (auto &c : cases) { send("/set?sp=226F"); send("/set?pidp=20"); plug(0, c[0]); run(200000); send("/set?sp=225F"); double f = c[0];
      for (int m = 0; m < c[2]; ++m) { f += (c[1] - c[0]) / c[2]; plug(0, f); run(60000); } for (; f < min(c[0] + 20, 222.); f += c[3]) { plug(0, f); run(60000); } CHECK(!safetyBlocksOutput()); CHECK(pid.getPidOutput() == 100 || f > 215); } } },
  {"looseplug", [] { // a probe that fell out, with a plug that loses contact for 3 seconds now and then
    cookAt(200); plug(0, 80); int m = 0; for (; m < 300 && !safetyBlocksOutput(); ++m) { run(60000); if (m % 9 == 8) { plug(0, -999); run(3000); plug(0, 80); run(14000); } } printf("  loose plug: stopped after %d minutes\n", m); CHECK(m < 40);
    plug(0, 100); send("/set?sp=226F"); press(PIN_BTN_UP); run(15000); CHECK(!off()); for (m = 0; m < 300 && !safetyBlocksOutput(); ++m) { run(60000); if (m % 9 == 8) { plug(0, -999); run(3000); plug(0, 100); run(14000); } } CHECK(m < 40); } },
  {"bigswing", [] { cookAt(200); plug(0, 80); run(100000); int m = 0; for (; m < 300 && !safetyBlocksOutput(); ++m) { plug(0, m / 5 % 2 ? 72 : 92); run(60000); } printf("  probe jumping by 20F: stopped after %d minutes\n", m); CHECK(m < 75); } },
  {"shortcycles", [] { // a good blower, running 1 second in 10
    board.tach = true; cookAt(100); run(5000); send("/set?fn=10"); send("/set?sp=-1"); for (int i = 0; i < 30; ++i) { run(10000); CHECK(!safetyIsSounding()); } board.jammed = true; run(100000); CHECK(safetyHasFault(FAULT_STALLED)); } },
  {"cyclesunplugged", [] { cookAt(100); send("/set?fn=10"); send("/set?sp=-3"); run(30000); CHECK(!safetyIsSounding()); board.blower = false; board.servoIdle = 0.018; run(80000); CHECK(safetyHasFault(FAULT_NO_BLOWER)); } },
  {"servodraws", [] { cookAt(100); run(5000); board.blower = false; board.servoIdle = 0.024; run(20000); CHECK(safetyHasFault(FAULT_NO_BLOWER)); } },
  {"smallblower", [] { board.blowerAmps = 0.09; cookAt(100); send("/set?sp=-5"); run(60000); CHECK(!safetyIsSounding()); send("/set?fn=10"); run(60000); CHECK(!safetyIsSounding()); } },
  {"serialflood", [] { // no room to answer: wait with the command, not with the blower
    cookAt(100); Serial.room = 100; Serial.in = "/set?sp=-20\n"; run(3000); CHECK(!pid.isManualOutputMode()); Serial.room = 4096; run(100); CHECK(pid.isManualOutputMode()); for (int i = 0; i < 20; ++i) Serial.in += "/config\n"; unsigned long t = until([] { return Serial.in.empty(); }, 1000); CHECK(t >= 19 && t < 100); } },
  {"random", [] { // faults at random, one after another and on top of each other
    for (int seed = 1; seed <= 3; ++seed) {
      srand(seed); if (seed == 1) { boot(); plug(0, 200); } bool lost = false; unsigned long lostAt = 0; int late = 0, wrong = 0;
      for (int i = 0; i < 1500; ++i) {
        switch (rand() % 22) {
          case 0: board.blower ^= 1; break; case 1: board.shortBlowerGnd = rand() % 3 == 0; break; case 2: board.shortBlowerServo = rand() % 3 == 0; break; case 3: board.outside = rand() % 4 ? 0 : rand() % 14; break;
          case 4: board.rail = rand() % 3 ? 15 : 4 + rand() % 12; break; case 5: board.railOhms = rand() % 3 ? 0.1 : 1.5; break; case 6: board.blowerFuseFaults = rand() % 6; break; case 7: board.servoFuseFaults = rand() % 6; break;
          case 8: board.servoJammed = rand() % 4 == 0; break; case 9: board.blowerAmps = 0.1 + rand() % 20 / 10.; break; case 10: ads2.present = rand() % 4; break; case 11: ads.present = rand() % 4; break; case 12: screen.present = rand() % 3; break;
          case 13: lost = rand() % 2; lostAt = fakeMillis; plug(0, lost ? -999 : 60 + rand() % 500); break; case 14: board.jammed = rand() % 4 == 0; break; case 15: board.tach ^= 1; break; case 16: press(PIN_BTN_LEFT + rand() % 4); break;
          case 17: send("/set?sp=-" + std::to_string(rand() % 101)); break; case 18: send("/set?sp=" + std::to_string(150 + rand() % 400) + "F"); break; case 19: if (rand() % 4 == 0) send("/set?sp=O"); break;
          case 20: { int ms = rand() % 90; stallControl = fakeMillis + ms; run(ms); break; } case 21: send("/set?fn=" + std::to_string(rand() % 60)); break;
        }
        for (int n = 1 + rand() % 1500; n > 0; --n) { run(1); if (lost && fakeMillis - lostAt > 2000 && !off()) ++late; if (fakeMillis % 5 == 0 && safetyBlocksOutput() && !off()) ++wrong; }
      }
      CHECK(late == 0); CHECK(wrong == 0); printf("  seed %d: %d blower starts, %d servo starts, at most %.2fV\n", seed, board.starts, board.servoStarts, board.peakVolts);
    } } },
  {"thermocouple2", [] { boot(); CHECK(pid.Probes[0]->getProbeType() == PROBETYPE_TC_ANALOG); CHECK(fabs(safetyThermocoupleZero() - 19.2) < 0.3); } },
};
// Each starts with the flash that the one before it left
static const char *const ORDER[] = {"start", "offsoon", "probe", "noprobe", "hot hot2", "fireout", "slowfire", "atmost", "fellout", "lid", "resume resume2 resume3 resume4 resume5", "crash crash2", "freeze", "slowscreen", "blowerfuse", "servofuse", "shortground", "shortservo", "outside", "jammedservo", "bigblower", "hugeblower", "sensor", "charger", "weakcharger", "unplugged", "stuck", "thermocouple thermocouple2", "ceiling", "latch latch2", "busyflash", "offserial offserial2", "pitdisabled", "turndown", "lidlong", "units units2", "checkedcold", "tachblip", "swinging", "dips", "looseplug", "bigswing", "shortcycles", "cyclesunplugged", "servodraws", "smallblower", "serialflood", "random"};

int main(int argc, char **argv) {
  if (std::string(argv[1]) == "list") { for (auto s : ORDER) { std::string t = s; for (char &c : t) if (c == ' ') c = ','; puts(t.c_str()); } return 0; }
  // Starts just before the ESP32 clock goes back to 0, which it does every 49 days
  fakeMillis = stallControl = 0u - 25000;
  prefsFile = argv[2]; tests.at(argv[1])(); checkAlways();
  printf("%s: %d passed, %d failed\n", argv[1], passed, failed);
  return failed != 0;
}
