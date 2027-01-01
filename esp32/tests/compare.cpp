// Runs one long scripted session and prints everything the firmware says and shows.
// Built twice, once with the original v4.3 source and once with the ESP32 port. The two
// outputs must be identical. See run.sh.
#include "hmcore.h"
#include <string>
void hmcoreSetup(); void hmcoreLoop();

static unsigned adc10[6] = {0, 0, 1023, 1023, 1023, 1023}; // by v4.3 analog pin number
static unsigned char heldButton;

#ifdef ORIGINAL
extern "C" void ADC_vect();
volatile unsigned ICR1, OCR1A, OCR1B, TCNT1, TCCR1A, TCCR1B, TIMSK1, ADCSRA, ADCSRB, ADMUX, TCCR2A, TCCR2B, WDTCSR, ACSR, DIDR0;
unsigned fakeAdc[16];
static uint8_t eeprom[256];
#include "econfig.h" // declares these as C functions
void econfig_read_block(void *d, const void *s, uint8_t n) { memcpy(d, eeprom + (uintptr_t)s, n); }
void econfig_write_block(const void *s, void *d, uint8_t n) { memcpy(eeprom + (uintptr_t)d, s, n); }
void econfig_write_byte(void *d, uint8_t v) { econfig_write_block(&v, d, 1); }
void econfig_write_word(void *d, uint16_t v) { econfig_write_block(&v, d, 2); }
void tone4khz_init() {} void tone4khz_begin(unsigned char) {} void tone4khz_end() {}
static void settle() { // let the original's own ADC interrupt code see the new inputs
  static const unsigned level[] = {0, 160, 720, 0, 560, 0, 0, 0, 320}; // v4.3 resistor ladder
  adc10[0] = level[heldButton];
  memcpy(fakeAdc, adc10, sizeof adc10); fakeAdc[14] = 341;
  for (int i = 0; i < 6000; ++i) ADC_vect();
}
static std::string row(int r) { return std::string((char *)lcd.ram[r], 16); }
#else
#include <Wire.h>
#include "outputs.h"
#include "safety.h"
// The original has no board supply, thermocouple or safety stops, so these do nothing here
void outputsSetup() {} void outputsDoWork() {} void outputsShutdown() {} void blowerRequest(unsigned char) {}
float outputsBlowerVolts() { return 0; } float outputsRailVolts() { return 0; } float outputsSetVolts() { return 0; } float outputsAmps() { return 0; } unsigned outputsBlowerRpm() { return 0; }
void safetySetup() {} void safetyDoWork() {} bool safetyBlocksOutput() { return false; } void safetyButton() {} void safetyCookChanged() {} void safetyProbeChanged() {} bool safetyIsSounding() { return false; } bool safetyText(char *, char *, bool) { return false; }
void safetyReport() {} void safetyReportIfChanged() {} void safetyStoreParam(unsigned char, int) {} int safetySetPointMax() { return 1000; }
bool thermocoupleRead(float *) { return false; } bool thermocoupleZero() { return false; } void controlLock() {} void controlUnlock() {}
void hmcoreLoop() { hmcoreCommands(); hmcoreControl(); hmcoreUi(); }
unsigned int analogReadOver(unsigned char pin, unsigned char bits) { return adc10[pin] * 16 >> (14 - bits); }
unsigned char analogReadRange(unsigned char) { return 0; }
unsigned int analogSupplyMillivolts() { return 3300; }
void adcDoWork() {} void buttonsDoWork() {} void halSetup() {} void buttonsInject(char) {}
unsigned char buttonsRead() { return heldButton; }
static void settle() {}
static std::string row(int r) { return screen.row(r); }
#endif

static void flushLog() {
  // Skip the version line and the port's own screen echo
  size_t p = 0; std::string &o = Serial.out;
  while (p < o.size()) {
    size_t e = o.find('\n', p); if (e == std::string::npos) break;
    std::string l = o.substr(p, e - p); p = e + 1;
    if (l.empty() || l[0] == '#' || l.find("UCID") != std::string::npos || l.find("HMOU") != std::string::npos) continue;
    printf("%lu %s\n", fakeMillis, l.c_str());
  }
  o.erase(0, p);
}
static void show() {
  static std::string last;
  std::string s = row(0) + "|" + row(1);
  for (char &c : s) if ((unsigned char)c < ' ') c = '0' + c;
  if (s != last && s.find("> HeaterMeter <") == std::string::npos) printf("%lu [%s]\n", fakeMillis, s.c_str());
  last = s;
}
static void run(unsigned long ms) {
  static int servo, backlight;
  for (unsigned long i = 0; i < ms; ++i) {
    ++fakeMillis; hmcoreLoop(); flushLog(); if (i % 50 == 0) show();
    if (pid.getServoTarget() != servo) printf("%lu servo %d\n", fakeMillis, servo = pid.getServoTarget());
    if (lcd.getBacklight() != backlight) printf("%lu backlight %d\n", fakeMillis, backlight = lcd.getBacklight());
  }
}
static void press(unsigned char b, int ms = 120) { heldButton = b; settle(); run(ms); heldButton = 0; settle(); run(400); show(); }
static void send(const char *s) { Serial.in += s; Serial.in += '\n'; run(20); }

// ADC reading for a ThermoWorks Pro-Series probe at a temperature in F
static unsigned probeAt(double f) {
  double k = (f - 32) / 1.8 + 273.15, lo = 0, hi = 20;
  for (int i = 0; i < 60; ++i) { double x = (lo + hi) / 2, inv = 7.3431401e-4 + 2.1574370e-4 * x + 9.5156860e-8 * x * x * x; (inv < 1 / k ? lo : hi) = x; }
  double r = exp(lo); return lround(1023 * r / (r + 10000));
}

int main() {
#ifdef ORIGINAL
  static TempProbe *early = nullptr; (void)early;
  extern TempProbe *firstProbe(); pid.Probes[TEMP_CTRL] = firstProbe(); // the AVR survives this null pointer, a PC doesn't
  memset(eeprom, 0xff, sizeof eeprom);
#endif
  fakeMillis = 100; clockStopped = true;
  hmcoreSetup(); settle();
  fakeMillis = 200;
  run(4000);
  double pit = 70, food = 40;
  const unsigned char L = BUTTON_LEFT, R = BUTTON_RIGHT, U = BUTTON_UP, D = BUTTON_DOWN;
  auto cook = [&](int seconds) {
    for (int i = 0; i < seconds; ++i) {
      pit += pid.getPidOutput() * 0.06 - (pit - 70) * 0.006; food += (pit - food) * 0.0008;
      adc10[5] = probeAt(pit); adc10[4] = probeAt(food); adc10[3] = probeAt(food + 15); settle(); run(1000);
    }
  };
  cook(2400);
  pit -= 60; cook(400);                                   // lid open, seen automatically
  press(L); cook(20); press(L); cook(60);                 // lid mode from the button
  for (int i = 0; i < 14; ++i) press(R);                  // every menu once
  press(L); press(R); press(U); press(U); press(D); heldButton = U; settle(); run(5000); heldButton = 0; settle(); run(400); press(L); // set point, with fast repeat
  cook(300);
  press(R); press(R); press(U); press(L); press(U); press(U); press(U); press(D); press(L); cook(60); // manual fan
  press(L, 1800); cook(10); press(L, 1800); cook(120);    // off and back on
  press(U); press(D); run(12000);
  adc10[5] = 1023; settle(); run(5000); adc10[5] = probeAt(pit); settle(); run(5000); // pit unplugged
  adc10[4] = 1023; adc10[3] = 1023; settle(); run(8000);
  adc10[2] = probeAt(150); settle(); run(8000);
  // Commands the Raspberry Pi can send
  const char *cmds[] = {"/config", "/set?sp=275F", "/set?ld=10,60", "/set?po=3,-4,5,-6", "/set?pidp=3.5", "/set?pidi=0.01", "/set?pidd=4", "/set?pn0=Grate", "/set?pn1=Brisket",
    "/set?pc0=1.14061e-3,2.32134e-4,9.63666e-8,1.0e+4,1", "/set?pc0=7.3431401e-4,2.1574370e-4,9.5156860e-8,1.0e+4,1", "/set?fn=10,80,60,190,16,90,20,50", "/set?tt=Hello,World", "/set?tp=1", "/set?lb=70,255,1,2,3,4", "/set?al=100,900,0,0", "/config"};
  for (const char *c : cmds) { send(c); run(1500); }
  adc10[3] = probeAt(120); settle(); cook(900);
  send("/set?fn=10,80,60,190,19,90,20,50"); cook(60);     // reversed fan and servo
  send("/set?fn=30,100,100,200,16,100,0,100"); cook(200); // 10-second cycling below minimum speed
  send("/set?al=0,300,0,0,130,0"); cook(400);             // alarms
  press(U); press(U); cook(60);
  for (int m : {0, 1, 2, 3, 255}) { char b[24]; snprintf(b, sizeof b, "/set?lb=70,%d", m); send(b); run(3000); } // big digits
  // The new firmware also converts probe offsets and alarm limits, which v4.3 leaves as they are.
  // web.py tests that, so there are none here.
  send("/set?po=0,0,0,0"); send("/set?al=0,0,0,0,0,0,0,0");
  send("/set?sp=110C"); cook(120); send("/set?sp=225F"); cook(120); send("/set?sp=-40F"); cook(20); send("/set?sp=O"); cook(5);
  for (int a = 1; a < 1023; a += 3) { adc10[5] = a; settle(); run(1000); } // the whole probe range
  flushLog();
}
