// Probe and cable current readings through two ADS1115 converters, replacing the AVR's
// free-running ADC.
//
// A thermistor and its 10k resistor divide the 3.3V supply, so what matters is the
// ratio of the probe voltage to the supply, not the voltage itself. The AVR got that
// for free by using the supply as its reference. The ADS1115 has its own reference,
// so one input measures the supply and each thermistor reading is divided by it.
#include <Arduino.h>
#include <Wire.h>
#include "grillpid.h"
#include "hal_esp32.h"
#include "outputs.h"
#include "safety.h"
#include "thermocouple.h"

enum { INPUT_PIT, INPUT_FOOD1, INPUT_FOOD2, INPUT_SUPPLY, INPUT_TC, INPUT_CABLE, INPUT_FOOD3, INPUT_COUNT };

#define SAMPLES        16    // per input, about 0.7 seconds of readings
#define CONVERSION_MS  9     // 128 samples per second, plus a margin
#define STALE_MS       800   // no reading for this long means the ADS1115 is gone
#define SUPPLY_MIN     24000 // 3.0V at 125uV per count
#define SUPPLY_MAX     28800 // 3.6V
#define CABLE_STALE_MS 200
#define CABLE_SAMPLES  4     // about 0.1 seconds

// On the sensitive range, 7.8125uV per count
#define TC_OPEN        7040  // 55mV. Type K stays below it, and R59 pulls an unplugged one above 60mV
#define TC_LOWEST      (-740) // -5.8mV
#define TC_INPUT_LOSS  0.0062f // the converter's own resistance loads the 2.2k resistors
#define TC_ZERO_MAX    40    // 0.3mV. A larger offset means the socket isn't shorted

struct InputState
{
  int16_t samples[SAMPLES];
  uint8_t count;
  uint8_t next;
  int16_t last;
  unsigned long lastTime;
};

static InputState inputs[INPUT_COUNT];

// Input and range bits of the config register. Thermistors: against GND, +/-4.096V.
// Thermocouple: A0 against A1, +/-0.256V. Cable current: A3 against GND, +/-0.256V.
static const uint16_t INPUT_CONFIG[INPUT_COUNT] = { 0x4200, 0x5200, 0x6200, 0x7200, 0x0a00, 0x7a00, 0x6200 };

struct Converter
{
  const uint8_t addr;
  const uint8_t order[4]; // the cable current is read every other time, to catch overloads quickly
  uint8_t step;
  bool converting;
  bool failed;
  unsigned long startTime; // or the time of the last failure
};

static Converter converters[2] = {
  { ADS1115_ADDR, { INPUT_PIT, INPUT_FOOD1, INPUT_FOOD2, INPUT_SUPPLY }, 0, false, false, 0 },
  { ADS1115_ADDR2, { INPUT_TC, INPUT_CABLE, INPUT_FOOD3, INPUT_CABLE }, 0, false, false, 0 },
};

// Single shot, 128 samples per second
static uint16_t configFor(uint8_t input)
{
  return 0x8000 | INPUT_CONFIG[input] | 0x0100 | 0x0080 | 0x0003;
}

static bool startConversion(uint8_t addr, uint8_t input)
{
  const uint16_t config = configFor(input);
  Wire.beginTransmission(addr);
  Wire.write((uint8_t)0x01);
  Wire.write((uint8_t)(config >> 8));
  Wire.write((uint8_t)(config & 0xff));
  return Wire.endTransmission() == 0;
}

static bool readRegister(uint8_t addr, uint8_t reg, uint16_t *value)
{
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission() != 0)
    return false;
  if (Wire.requestFrom(addr, (uint8_t)2) != 2)
    return false;
  const uint8_t high = Wire.read();
  *value = ((uint16_t)high << 8) | (uint8_t)Wire.read();
  return true;
}

static bool isFresh(uint8_t input)
{
  return inputs[input].count != 0 && millis() - inputs[input].lastTime < STALE_MS;
}

static long average(uint8_t input, int scale = 1)
{
  long sum = 0;
  for (uint8_t i = 0; i < inputs[input].count; ++i)
    sum += inputs[input].samples[i];
  return sum * scale / inputs[input].count;
}

static bool supplyIsGood(void)
{
  if (!isFresh(INPUT_SUPPLY))
    return false;
  const long supply = average(INPUT_SUPPLY);
  return supply >= SUPPLY_MIN && supply <= SUPPLY_MAX;
}

// An unplugged jack is pulled up to the supply. The ADS1115 input draws a little
// current through the 10k resistor, so an open jack reads slightly below the supply.
// 99% is a probe resistance of about 1M, colder than any cook.
static bool isOpen(uint8_t input, int16_t raw)
{
  switch (input)
  {
    case INPUT_SUPPLY:
    case INPUT_CABLE:
      return false;
    case INPUT_TC:
      return raw > TC_OPEN || raw < TC_LOWEST;
    default:
      return inputs[INPUT_SUPPLY].count != 0 && raw > average(INPUT_SUPPLY) * 99 / 100;
  }
}

static void addSample(uint8_t input, int16_t raw)
{
  InputState &s = inputs[input];
  // Never average across a probe being plugged in or unplugged, or across a gap:
  // the result would look like a real temperature
  if (s.count != 0 && (!isFresh(input) || isOpen(input, raw) != isOpen(input, s.last)))
    s.count = s.next = 0;
  s.samples[s.next] = raw;
  s.next = (s.next + 1) % SAMPLES;
  if (s.count < SAMPLES)
    ++s.count;
  s.last = raw;
  s.lastTime = millis();
}

static void converterDoWork(Converter &c)
{
  const uint8_t input = c.order[c.step];
  if (c.converting)
  {
    if (millis() - c.startTime < CONVERSION_MS)
      return;
    uint16_t value;
    // The top bit of the config register is set once the conversion has finished
    if (readRegister(c.addr, 0x01, &value))
    {
      if (!(value & 0x8000) && millis() - c.startTime < 5 * CONVERSION_MS)
        return;
      // If the settings differ, the ADS1115 was reset and its result means nothing
      if (value == configFor(input) && readRegister(c.addr, 0x00, &value))
        addSample(input, (int16_t)value);
    }
    c.step = (c.step + 1) % 4;
    c.converting = false;
  }

  // After a failure, wait before trying again so a missing converter doesn't slow the rest
  if (c.failed && millis() - c.startTime < 250)
    return;
  c.failed = !startConversion(c.addr, c.order[c.step]);
  c.converting = !c.failed;
  c.startTime = millis();
}

void adcDoWork(void)
{
  // One converter per call. A bus fault then costs one timeout, not two
  static uint8_t turn;
  turn ^= 1;
  converterDoWork(converters[turn]);
}

bool cableCurrent(float *amps)
{
  const InputState &s = inputs[INPUT_CABLE];
  if (s.count == 0 || millis() - s.lastTime >= CABLE_STALE_MS)
    return false;
  const uint8_t n = min((int)s.count, CABLE_SAMPLES);
  long sum = 0;
  for (uint8_t i = 1; i <= n; ++i)
    sum += s.samples[(s.next + SAMPLES - i) % SAMPLES];
  *amps = sum * (0.256f / 32768 / 0.05f) / n; // 0.05 ohm
  return true;
}

bool socketTemperature(float *celsius)
{
  // 32.4k to the supply, 10k thermistor to GND. The ESP32's own converter is good enough here
  const float supply = analogSupplyMillivolts();
  float mv = 0;
  for (uint8_t i = 0; i < 8; ++i)
    mv += analogReadMilliVolts(PIN_SOCKET_TEMP) / 8.0f;
  if (!supplyIsGood() || mv <= 0 || mv >= supply)
    return false;
  // TDK curve 8016, fitted at 0, 25 and 60C
  const float l = log(32400.0f * mv / (supply - mv));
  const float t = 1.0f / (1.12759803e-3f + 2.34360402e-4f * l + 8.68781479e-8f * l * l * l) - 273.15f;
  if (!(t > -40.0f && t < 100.0f)) // a broken or shorted sensor
    return false;
  *celsius = t;
  return true;
}

bool thermocoupleRead(float *celsius)
{
  float socket;
  if (!isFresh(INPUT_TC) || isOpen(INPUT_TC, inputs[INPUT_TC].last) || !socketTemperature(&socket))
    return false;
  long sum = 0;
  for (uint8_t i = 0; i < inputs[INPUT_TC].count; ++i)
    sum += inputs[INPUT_TC].samples[i];
  const float counts = (float)sum / inputs[INPUT_TC].count - safetyThermocoupleZero();
  const float mv = counts * 7.8125e-3f / (1.0f - TC_INPUT_LOSS) + typeKMillivolts(socket);
  if (!(mv > -5.8f && mv < 54.8f))
    return false;
  *celsius = typeKCelsius(mv);
  return true;
}

bool thermocoupleZero(void)
{
  const InputState &s = inputs[INPUT_TC];
  if (!isFresh(INPUT_TC) || s.count < SAMPLES)
    return false;
  int16_t low = 32767, high = -32768;
  for (uint8_t i = 0; i < SAMPLES; ++i)
  {
    low = min(low, s.samples[i]);
    high = max(high, s.samples[i]);
  }
  if (low < -TC_ZERO_MAX || high > TC_ZERO_MAX || high - low > 8)
    return false;
  safetyStoreThermocoupleZero((float)average(INPUT_TC, 16) / 16);
  return true;
}

extern GrillPid pid;

static int inputForChannel(unsigned char pin)
{
  switch (pin)
  {
    case ADC_PIT:   return pid.Probes[TEMP_PIT]->getProbeType() == PROBETYPE_TC_ANALOG ? INPUT_TC : INPUT_PIT;
    case ADC_FOOD1: return INPUT_FOOD1;
    case ADC_FOOD2: return INPUT_FOOD2;
    case ADC_FOOD3: return INPUT_FOOD3;
    default:        return -1;
  }
}

unsigned int analogReadOver(unsigned char pin, unsigned char bits)
{
  if (pin == APIN_FFEEDBACK)
    // As on the v4.3: a 22k/68k divider and a 3.3V reference
    return constrain(outputsBlowerVolts() * (22.0f / 90.0f / 3.3f) * (1 << bits), 0.0f, (float)((1 << bits) - 1));

  // The calculations expect 14 bits, made of 16 AVR readings of up to 1023.
  // Full scale means "no probe", so anything untrustworthy reads as that.
  const long FULL = 1023L * 16;
  long value = FULL;
  const int input = inputForChannel(pin);
  if (input >= 0 && input != INPUT_TC && isFresh(input) && supplyIsGood() && !isOpen(input, inputs[input].last))
    value = constrain((average(input) * FULL + average(INPUT_SUPPLY) / 2) / average(INPUT_SUPPLY), 0L, FULL);
  return (unsigned int)value >> (14 - bits);
}

unsigned char analogReadRange(unsigned char pin)
{
  const int input = inputForChannel(pin);
  if (input < 0 || !isFresh(input) || !supplyIsGood())
    return 0;
  int16_t low = 32767, high = -32768;
  for (uint8_t i = 0; i < inputs[input].count; ++i)
  {
    low = min(low, inputs[input].samples[i]);
    high = max(high, inputs[input].samples[i]);
  }
  return constrain((long)(high - low) * 256 / average(INPUT_SUPPLY), 0L, 255L);
}

unsigned int analogSupplyMillivolts(void)
{
  return isFresh(INPUT_SUPPLY) ? average(INPUT_SUPPLY) / 8 : 0;
}
