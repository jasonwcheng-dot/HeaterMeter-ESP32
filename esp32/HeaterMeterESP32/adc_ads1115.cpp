// Probe readings through an ADS1115, replacing the AVR's free-running ADC.
//
// A thermistor and its 10k resistor divide the 3.3V supply, so what matters is the
// ratio of the probe voltage to the supply, not the voltage itself. The AVR got that
// for free by using the supply as its reference. The ADS1115 has its own reference,
// so one input measures the supply and each reading is divided by it.
#include <Arduino.h>
#include <Wire.h>
#include "grillpid.h"
#include "hal_esp32.h"

#define INPUT_SUPPLY   3
#define INPUT_COUNT    4
#define SAMPLES        16    // per input, about 0.6 seconds of readings
#define CONVERSION_MS  9     // 128 samples per second, plus a margin
#define STALE_MS       1500  // no reading for this long means the ADS1115 is gone
#define SUPPLY_MIN     24000 // 3.0V at 125uV per count
#define SUPPLY_MAX     28800 // 3.6V

struct InputState
{
  int16_t samples[SAMPLES];
  uint8_t count;
  uint8_t next;
  int16_t last;
  unsigned long lastTime;
};

static InputState inputs[INPUT_COUNT];
static uint8_t currentInput;
static bool converting;
static unsigned long startTime;

// Single shot, input against GND, +/-4.096V range, 128 samples per second
static uint16_t configFor(uint8_t input)
{
  return 0x8000 | ((4 + input) << 12) | 0x0200 | 0x0100 | 0x0080 | 0x0003;
}

static bool startConversion(uint8_t input)
{
  const uint16_t config = configFor(input);
  Wire.beginTransmission(ADS1115_ADDR);
  Wire.write((uint8_t)0x01);
  Wire.write((uint8_t)(config >> 8));
  Wire.write((uint8_t)(config & 0xff));
  return Wire.endTransmission() == 0;
}

static bool readRegister(uint8_t reg, uint16_t *value)
{
  Wire.beginTransmission(ADS1115_ADDR);
  Wire.write(reg);
  if (Wire.endTransmission() != 0)
    return false;
  if (Wire.requestFrom((uint8_t)ADS1115_ADDR, (uint8_t)2) != 2)
    return false;
  const uint8_t high = Wire.read();
  *value = ((uint16_t)high << 8) | (uint8_t)Wire.read();
  return true;
}

static bool isFresh(uint8_t input)
{
  return inputs[input].count != 0 && millis() - inputs[input].lastTime < STALE_MS;
}

static long average(uint8_t input)
{
  long sum = 0;
  for (uint8_t i = 0; i < inputs[input].count; ++i)
    sum += inputs[input].samples[i];
  return sum / inputs[input].count;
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
static bool isOpen(int16_t raw)
{
  return inputs[INPUT_SUPPLY].count != 0 && raw > average(INPUT_SUPPLY) * 99 / 100;
}

static void addSample(uint8_t input, int16_t raw)
{
  InputState &s = inputs[input];
  // Never average across a probe being plugged in or unplugged, or across a gap:
  // the result would look like a real temperature
  if (s.count != 0 && (!isFresh(input) || (input != INPUT_SUPPLY && isOpen(raw) != isOpen(s.last))))
    s.count = s.next = 0;
  s.samples[s.next] = raw;
  s.next = (s.next + 1) % SAMPLES;
  if (s.count < SAMPLES)
    ++s.count;
  s.last = raw;
  s.lastTime = millis();
}

void adcDoWork(void)
{
  if (converting)
  {
    if (millis() - startTime < CONVERSION_MS)
      return;
    uint16_t value;
    // The top bit of the config register is set once the conversion has finished
    if (readRegister(0x01, &value))
    {
      if (!(value & 0x8000) && millis() - startTime < 5 * CONVERSION_MS)
        return;
      // If the settings differ, the ADS1115 was reset and its result means nothing
      if (value == configFor(currentInput) && readRegister(0x00, &value))
        addSample(currentInput, (int16_t)value);
    }
    currentInput = (currentInput + 1) % INPUT_COUNT;
    converting = false;
  }

  // After a failure, wait before trying again so a missing board doesn't slow the menu
  static unsigned long lastFailure;
  static bool failed;
  if (failed && millis() - lastFailure < 250)
    return;
  failed = !startConversion(currentInput);
  if (failed)
    lastFailure = millis();
  else
  {
    converting = true;
    startTime = millis();
  }
}

static int inputForChannel(unsigned char pin)
{
  switch (pin)
  {
    case ADC_PIT:   return 0;
    case ADC_FOOD1: return 1;
    case ADC_FOOD2: return 2;
    default:        return -1; // Food 3 has no input yet: the supply uses it
  }
}

unsigned int analogReadOver(unsigned char pin, unsigned char bits)
{
  if (pin == APIN_FFEEDBACK)
    return 0; // No blower supply to measure yet. This must be a real reading before a
              // blower is connected, or the voltage control will drive it to maximum.

  // The calculations expect 14 bits, made of 16 AVR readings of up to 1023.
  // Full scale means "no probe", so anything untrustworthy reads as that.
  const long FULL = 1023L * 16;
  long value = FULL;
  const int input = inputForChannel(pin);
  if (input >= 0 && isFresh(input) && supplyIsGood() && !isOpen(inputs[input].last))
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
