// Tests the ESP32 hardware layer against a simulated ADS1115, screen and buttons.
#include "hmcore.h"
#include "econfig.h"
#include <Wire.h>
#include <Preferences.h>
extern int pinLevel[64]; extern uint32_t buzzerDuty, buzzerHz;
static int passed, failed;
#define CHECK(c) do { if (c) ++passed; else { ++failed; printf("FAILED line %d: %s  [%s|%s] pit %.1f%c\n", __LINE__, #c, screen.row(0).c_str(), screen.row(1).c_str(), pid.Probes[0]->Temperature, pid.Probes[0]->getTempStatus()); } } while (0)
static void run(unsigned long ms) { for (unsigned long t = fakeMillis + ms; fakeMillis < t;) { ++fakeMillis; hmcoreLoop(); } }
static double supply = 3.3;
static void plug(int input, double f) { // f < -400 means unplugged
  double r = 1e12;
  if (f > -400) {
    double k = (f - 32) / 1.8 + 273.15, lo = 0, hi = 20;
    for (int i = 0; i < 60; ++i) { double x = (lo + hi) / 2, inv = 7.3431401e-4 + 2.1574370e-4 * x + 9.5156860e-8 * x * x * x; (inv < 1 / k ? lo : hi) = x; }
    r = exp(lo);
  }
  r = 1 / (1 / r + 1 / 6e6); // the ADS1115 input loads the divider
  ads.volts[input] = supply * r / (r + 10000);
}
static void setSupply(double v) { for (double &x : ads.volts) x *= v / supply; supply = v; }
static void press(int pin, int ms = 100) { // with contact bounce
  for (int i = 0; i < 5; ++i) { pinLevel[pin] ^= 1; run(1); } pinLevel[pin] = LOW; run(ms);
  for (int i = 0; i < 5; ++i) { pinLevel[pin] ^= 1; run(1); } pinLevel[pin] = HIGH; run(350);
}
static bool shows(const char *s) { return (screen.row(0) + "|" + screen.row(1)).find(s) != std::string::npos; }

int main(int argc, char **argv) {
  prefsFile = argv[1]; const std::string stage = argv[2];
  for (int i = 0; i < 3; ++i) plug(i, -999);
  if (stage == "nohardware") { ads.present = screen.present = false; }
  if (stage == "badflash") { // offsets are those of the v4.3 settings layout
    econfig_setup(); const float nan = NAN, inf = INFINITY, minus = -10000;
    econfig_write_word((void *)2, 0x8000); econfig_write_block(&nan, (void *)11, 4);
    econfig_write_byte((void *)(64 + 13), 7); econfig_write_block(&inf, (void *)(64 + 21), 4); econfig_write_block(&minus, (void *)(64 + 37 + 21 + 12), 4); econfig_flush();
  }
  hmcoreSetup(); run(3000);
  TempProbe &pit = *pid.Probes[TEMP_PIT];

  if (stage == "first") {
    CHECK(pid.getSetPoint() == 225); CHECK(shows("- No Pit Probe -")); CHECK(pid.getPidOutput() == 0);
    for (double v : {3.2, 3.3, 3.4}) { // a drifting supply must not move the reading
      setSupply(v);
      for (double f : {32., 100., 212., 225., 400., 600.}) {
        plug(0, f); run(2500);
        printf("  supply %.1fV, probe %5.1fF, reads %.2fF\n", v, f, pit.Temperature);
        CHECK(pit.hasTemperature() && fabs(pit.Temperature - f) < (f < 50 ? 2.5 : 1.0));
      }
    }
    setSupply(3.3); plug(0, 200); plug(1, 140); run(1500); pid.setSetPoint(225); run(1500); // clears lid mode after the big drop
    CHECK(shows("Pit:200")); CHECK(pid.getPidOutput() > 80);
    // Unplugging: never a made-up temperature on the way, and no output within 2 seconds
    plug(0, -999); bool madeUp = false; unsigned long t0 = fakeMillis, off = 0;
    while (fakeMillis < t0 + 4000) { run(1); if (pit.hasTemperature() && fabs(pit.Temperature - 200) > 1) madeUp = true; if (!off && pid.getPidOutput() == 0) off = fakeMillis - t0; }
    CHECK(!madeUp); CHECK(off > 0 && off <= 2000); printf("  output 0 after %lums unplugged\n", off);
    t0 = fakeMillis; plug(0, 200); while (fakeMillis < t0 + 4000) { run(1); if (pit.hasTemperature() && fabs(pit.Temperature - 200) > 1) madeUp = true; }
    CHECK(!madeUp); CHECK(pit.hasTemperature());
    // Losing the converter, or its supply reading, must look like no probe
    ads.present = false; run(3500); CHECK(!pit.hasTemperature()); CHECK(pid.getPidOutput() == 0); ads.present = true; run(3000); CHECK(pit.hasTemperature());
    ads.volts[3] = 1.0; run(2500); CHECK(!pit.hasTemperature()); ads.volts[3] = 3.3; run(3000); CHECK(pit.hasTemperature());
    CHECK(!pid.Probes[TEMP_FOOD3]->hasTemperature());
    // Buttons
    press(PIN_BTN_RIGHT); CHECK(shows("Set temperature:")); CHECK(shows("225"));
    press(PIN_BTN_UP); CHECK(shows("230")); press(PIN_BTN_DOWN); press(PIN_BTN_DOWN); CHECK(shows("220"));
    press(PIN_BTN_LEFT); CHECK(shows("Pit:")); CHECK(pid.getSetPoint() == 220);
    press(PIN_BTN_LEFT); CHECK(shows("Lid")); press(PIN_BTN_LEFT); CHECK(!shows("Lid"));
    press(PIN_BTN_LEFT, 1800); CHECK(shows("[Off]")); press(PIN_BTN_LEFT, 1800); CHECK(!shows("[Off]"));
    Serial.in = "r\n"; run(600); CHECK(shows("Set temperature:")); Serial.in = "l\n"; run(600); Serial.in = "L\n"; run(2500); CHECK(shows("[Off]")); Serial.in = "L\n"; run(2500); CHECK(!shows("[Off]"));
    // Manual fan: down must go down, which fails if char is unsigned
    pid.setPidOutput(50); run(300); press(PIN_BTN_DOWN); CHECK(pid.getPidOutput() == 45); press(PIN_BTN_LEFT); CHECK(pid.getPidOutput() == 44); pid.setSetPoint(220);
    // Reset only with Yes then Right
    auto toReset = [] { for (int i = 0; i < 20 && !shows("Reset config?"); ++i) press(PIN_BTN_RIGHT); };
    run(1000); toReset(); CHECK(shows("Reset config?")); press(PIN_BTN_UP); CHECK(shows("Yes")); run(12000); CHECK(pid.getSetPoint() == 220);
    toReset(); press(PIN_BTN_UP); press(PIN_BTN_LEFT); CHECK(pid.getSetPoint() == 220);
    toReset(); press(PIN_BTN_UP); press(PIN_BTN_RIGHT); CHECK(pid.getSetPoint() == 225); press(PIN_BTN_LEFT);
    // Alarm: buzzer, screen, any button silences
    Serial.in = "/set?al=0,150\n"; run(1500); plug(0, 100); run(3000); plug(0, 200); run(3000); CHECK(shows("ALARM HIGH"));
    bool beeped = false; for (int i = 0; i < 1500; ++i) { run(1); beeped |= buzzerDuty != 0; } CHECK(beeped); CHECK(buzzerHz == 4000);
    int on = 0; while (buzzerDuty) run(1); while (!buzzerDuty) run(1); while (buzzerDuty) { run(1); ++on; } CHECK(on >= 98 && on <= 103);
    press(PIN_BTN_UP); run(2000); CHECK(!shows("ALARM")); CHECK(buzzerDuty == 0);
    // A screen that misses a message, loses power or is garbled must recover, not freeze
    Serial.in = "/set?al=0,-1\n"; run(500);
    plug(0, 205); screen.nacks = 1; run(6000); CHECK(shows("Pit:205"));
    screen.present = false; plug(0, 210); run(5000); screen = FakeLcd(); run(5000); CHECK(shows("Pit:210"));
    memset(screen.ram, 'x', sizeof screen.ram); screen.high = false; run(61000); CHECK(shows("Pit:210")); CHECK(!shows("x"));
    // An ADS1115 that resets in the middle of a reading must not add a false one
    double worst = 0; for (int i = 0; i < 300; ++i) { run(37); ads.config = 0x8583; ads.busy = false; ads.result = 0; run(200); if (pit.hasTemperature()) worst = max(worst, fabs(pit.Temperature - 210.1)); } CHECK(worst < 0.5);
    // A shorted probe is no temperature
    double v = ads.volts[0]; ads.volts[0] = 0; run(3000); CHECK(!pit.hasTemperature()); CHECK(pid.getPidOutput() == 0); ads.volts[0] = v; run(3000);
    // Commands with impossible values
    for (const char *c : {"/set?sp=65536F", "/set?sp=40000F"}) { Serial.in = std::string(c) + "\n"; run(100); CHECK(pid.getSetPoint() == 1000); }
    float a0 = pit.Steinhart[0];
    for (const char *c : {"/set?pc0=1e99", "/set?pc0=nan", "/set?pidp=nan", "/set?pidi=1e99", "/set?pc0,,,,-10000", "/set?sp=-2147483648F", "/set?pc1,,,,,7", "/set?pc0,,,,,3", "/set?sp=", "/set?pc", "/set?pn", "/set?pid", "/set?", "/"}) { Serial.in = std::string(c) + "\n"; run(1100); }
    CHECK(pit.Steinhart[0] == a0); CHECK(isfinite(pid.Pid[PIDP]) && isfinite(pid.Pid[PIDI])); CHECK(pit.getProbeType() == PROBETYPE_INTERNAL); CHECK(pid.Probes[1]->getProbeType() == PROBETYPE_INTERNAL);
    CHECK(pit.Steinhart[3] == 10000); CHECK(isfinite(pit.Temperature) && isfinite(pit.TemperatureAvg));
    Serial.in = "/set?ld=256,99999\n"; run(100); CHECK(pid.LidOpenOffset == 100); CHECK(pid.getLidOpenDuration() == 65535); Serial.in = "/set?ld=6,240\n"; run(100);
    Serial.in = "/set?po=70000,-70000\n"; run(100); CHECK(pit.Offset == 200); CHECK(pid.Probes[1]->Offset == -200); Serial.in = "/set?po=0,0\n"; run(100);
    Serial.in = "/set?al=-70000,70000\n"; run(100); CHECK(pit.Alarms.getHigh() == 32767); CHECK(pit.Alarms.getLow() == -32767); Serial.in = "/set?al=-40,-200\n"; run(100);
    Serial.in = "/set?fn=-1,300,90,210,16,300,0,300\n"; run(100); CHECK(pid.getFanMinSpeed() == 0); CHECK(pid.getFanMaxSpeed() == 100); CHECK(pid.getServoActiveCeil() == 100); Serial.in = "/set?fn=0,100,100,200,16,100,0,100\n"; run(100);
    // The hidden diagnostics page
    Serial.in = "/set?sp=225F\n"; run(1000); Serial.in = "r\n"; run(600); Serial.in = "r\n"; run(600); CHECK(shows("Manual fan mode")); Serial.in = "L\n"; run(2500); CHECK(shows("Thermis"));
    for (int i = 0; i < 6; ++i) { press(PIN_BTN_RIGHT); if (i == 3) CHECK(shows("3V3=3300")); } press(PIN_BTN_LEFT, 1800); CHECK(shows("Pit:"));
    // Backlight, then settings that must survive a restart
    screen.light = true; Serial.in = "/set?lb=0\n"; run(100); CHECK(!screen.light); Serial.in = "/set?lb=50\n"; run(100); CHECK(screen.light);
    run(3000); int w = prefsWrites; for (int i = 0; i < 5; ++i) { Serial.in = "/set?ld=6," + std::to_string(100 + i) + "\n"; run(200); } run(3000); CHECK(prefsWrites == w + 1);
    Serial.in = "/set?sp=265F\n"; run(100); Serial.in = "/set?po=-5,7,-200,200\n"; run(100); Serial.in = "/set?pn1=Brisket\n"; run(100); Serial.in = "/set?al=-40,310\n"; run(3000);
  } else if (stage == "restart") {
    CHECK(pid.getSetPoint() == 265); CHECK(pit.Offset == -5); CHECK(pid.Probes[1]->Offset == 7); CHECK(pid.Probes[2]->Offset == -200); CHECK(pid.Probes[3]->Offset == 200);
    CHECK(pit.Alarms.getHigh() == 310); CHECK(pit.Alarms.getLow() == -40); CHECK(pid.getLidOpenDuration() == 104);
    plug(1, 140); run(4000); for (int i = 0; i < 3 && !shows("Brisket"); ++i) run(5000); CHECK(shows("Brisket"));
    Serial.in = "/set?al=1,1,1,1,1,1,1,1,99,99,99,99\n"; run(100); CHECK(pid.Probes[3]->Alarms.getLow() == 1); // extra values are ignored
  } else if (stage == "badflash") { // impossible values already saved
    CHECK(pid.getSetPoint() == 225); CHECK(pid.Pid[PIDP] == 4.0f); CHECK(pit.Steinhart[0] > 7e-4 && pit.Steinhart[0] < 8e-4); CHECK(pid.Probes[1]->Steinhart[3] == 10000); CHECK(pit.getProbeType() == PROBETYPE_INTERNAL);
    Serial.in = "/config\n"; run(1000); plug(0, 200); run(3000); CHECK(fabs(pit.Temperature - pit.Offset - 200) < 1); // the offset saved earlier is valid and stays
  } else if (stage == "nohardware") {
    CHECK(!pit.hasTemperature()); CHECK(pid.getPidOutput() == 0); CHECK(Serial.out.find("# |- No Pit Probe -|") != std::string::npos);
    Serial.in = "r\n"; run(600); CHECK(Serial.out.find("Set temperature:") != std::string::npos);
  }
  printf("%s: %d passed, %d failed\n", stage.c_str(), passed, failed);
  return failed != 0;
}
