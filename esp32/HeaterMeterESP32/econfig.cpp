// Settings storage in ESP32 flash, in place of the AVR's EEPROM.
#include <Arduino.h>
#include <Preferences.h>
#include "econfig.h"

#define ECONFIG_SIZE 256
#define SAVE_DELAY_MS 2000

static Preferences prefs;
static uint8_t image[ECONFIG_SIZE];
static bool dirty;
static unsigned long lastChange;

void econfig_setup(void)
{
  // Blank EEPROM reads as 0xff. HeaterMeter then loads its defaults.
  memset(image, 0xff, sizeof(image));
  prefs.begin("heatermeter", false);
  if (prefs.getBytesLength("econfig") == sizeof(image))
    prefs.getBytes("econfig", image, sizeof(image));
}

void econfig_flush(void)
{
  if (!dirty)
    return;
  if (prefs.putBytes("econfig", image, sizeof(image)) == sizeof(image))
    dirty = false;
  else
    lastChange = millis(); // try again later
}

void econfig_doWork(void)
{
  if (dirty && millis() - lastChange >= SAVE_DELAY_MS)
    econfig_flush();
}

void econfig_read_block(void *_dst, const void *_src, uint8_t n)
{
  const uintptr_t addr = (uintptr_t)_src;
  if (addr + n <= sizeof(image))
    memcpy(_dst, &image[addr], n);
}

void econfig_write_block(const void *_src, void *_dst, uint8_t n)
{
  const uintptr_t addr = (uintptr_t)_dst;
  if (addr + n > sizeof(image) || memcmp(&image[addr], _src, n) == 0)
    return;
  memcpy(&image[addr], _src, n);
  dirty = true;
  lastChange = millis();
}

void econfig_write_byte(void *_dst, uint8_t val)
{
  econfig_write_block(&val, _dst, sizeof(val));
}

void econfig_write_word(void *_dst, uint16_t val)
{
  econfig_write_block(&val, _dst, sizeof(val));
}
