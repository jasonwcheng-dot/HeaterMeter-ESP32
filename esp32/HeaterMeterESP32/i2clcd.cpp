// 16x2 character screen on a PCF8574 I2C board.
#include <Wire.h>
#include "i2clcd.h"
#include "hal_esp32.h"

// Usual wiring: P0=RS, P1=RW, P2=E, P3=backlight, P4-P7=D4-D7
#define LCD_RS 0x01
#define LCD_E  0x04

bool I2cLcd::probe(void)
{
  // PCF8574 uses 0x20-0x27, PCF8574A uses 0x38-0x3F
  for (uint8_t a = 0x20; a <= 0x3f; ++a)
  {
    if (a > 0x27 && a < 0x38)
      continue;
    Wire1.beginTransmission(a);
    if (Wire1.endTransmission() == 0)
    {
      _addr = a;
      return true;
    }
  }
  return false;
}

void I2cLcd::sendNibble(uint8_t nibble)
{
  const uint8_t pins = (nibble << 4) | _light;
  Wire1.beginTransmission(_addr);
  Wire1.write((uint8_t)(pins | LCD_E));
  Wire1.write(pins);
  if (Wire1.endTransmission() != 0)
    _addr = 0; // doWork() starts again
}

void I2cLcd::send(uint8_t value, uint8_t rs)
{
  const uint8_t high = (value & 0xf0) | rs | _light;
  const uint8_t low = (value << 4) | rs | _light;
  Wire1.beginTransmission(_addr);
  Wire1.write(high);
  Wire1.write((uint8_t)(high | LCD_E));
  Wire1.write(high);
  Wire1.write(low);
  Wire1.write((uint8_t)(low | LCD_E));
  Wire1.write(low);
  // At 100kHz the next byte takes longer than the 37us the screen needs.
  // If this fails, the screen was unplugged.
  if (Wire1.endTransmission() != 0)
    _addr = 0;
}

bool I2cLcd::begin(void)
{
  memset(_text, ' ', sizeof(_text));
  memset(_mirrored, 0, sizeof(_mirrored));
  delay(50); // the screen needs this after power-up
  if (probe())
    start();
  return _addr != 0;
}

// Sets the screen up from any state and has doWork() redraw everything
void I2cLcd::start(void)
{
  _lastStart = millis();
  sendNibble(0x3); delay(5);
  sendNibble(0x3); delay(1);
  sendNibble(0x3); delay(1);
  sendNibble(0x2); delay(1); // 4-bit mode
  if (_addr == 0)
    return;
  send(0x28, 0);             // two lines
  send(0x06, 0);             // write left to right
  send(0x02, 0); delay(2);   // undo any sideways shift
  send(0x0c, 0);             // display on, no cursor
  for (uint8_t row = 0; row < ROWS; ++row)
    for (uint8_t col = 0; col < COLS; ++col)
      _shown[row][col] = ~_text[row][col];
  _glyphsChanged = 0xff;
  _blinkShown = false;
}

void I2cLcd::clear(void)
{
  memset(_text, ' ', sizeof(_text));
  home();
}

size_t I2cLcd::write(uint8_t c)
{
  // Some menus write past the edge, which the real screen hides
  if (_row < ROWS && _col < COLS)
    _text[_row][_col] = c;
  if (_col < 0xff)
    ++_col;
  return 1;
}

void I2cLcd::createChar_P(uint8_t location, const char *p)
{
  location &= 7;
  memcpy_P(_glyphs[location], p, 8);
  _glyphsChanged |= 1 << location;
  home(); // as the original driver does
}

void I2cLcd::setBacklight(uint8_t v, bool store)
{
  v = min(v, (uint8_t)100);
  if (store)
    _backlight = v;
  _light = v ? 0x08 : 0x00; // doWork() sends it
}

void I2cLcd::doWork(void)
{
  mirror();

  // A screen that misses one message would otherwise keep showing an old temperature.
  // Look for a lost screen every 2 seconds, and redraw a working one every minute in
  // case electrical noise has garbled it.
  if (millis() - _lastStart >= (_addr == 0 ? 2000UL : 60000UL))
  {
    _lastStart = millis();
    if (_addr != 0 || probe())
      start();
  }
  if (_addr == 0)
    return;

  if (_light != _lightShown)
  {
    Wire1.beginTransmission(_addr);
    Wire1.write(_light);
    if (Wire1.endTransmission() == 0)
      _lightShown = _light;
  }

  for (uint8_t g = 0; g < 8 && _addr != 0; ++g)
    if (_glyphsChanged & (1 << g))
    {
      send(0x40 | (g << 3), 0);
      for (uint8_t i = 0; i < 8; ++i)
        send(_glyphs[g][i] & 0x1f, LCD_RS);
    }
  if (_addr == 0)
    return;
  _glyphsChanged = 0;

  bool moved = false;
  for (uint8_t row = 0; row < ROWS; ++row)
  {
    int at = -1;
    for (uint8_t col = 0; col < COLS; ++col)
    {
      if (_text[row][col] == _shown[row][col])
        continue;
      if (at != col)
        send(0x80 | (row ? 0x40 : 0x00) | col, 0);
      send(_text[row][col], LCD_RS);
      if (_addr == 0)
        return; // start() redraws it all once the screen answers again
      _shown[row][col] = _text[row][col];
      at = col + 1;
      moved = true;
    }
  }

  if (_blink != _blinkShown)
  {
    send(_blink ? 0x0d : 0x0c, 0);
    _blinkShown = _blink;
    moved = true;
  }
  if (_blink && moved && _row < ROWS && _col < COLS)
    send(0x80 | (_row ? 0x40 : 0x00) | _col, 0);
}

void I2cLcd::mirror(void)
{
#if MIRROR_LCD_TO_SERIAL
  if (memcmp(_mirrored, _text, sizeof(_text)) == 0)
    return;
  memcpy(_mirrored, _text, sizeof(_text));
  for (uint8_t row = 0; row < ROWS; ++row)
  {
    // Starts with # so it can't be mistaken for a HeaterMeter message, which starts with $
    Serial.print(F("# |"));
    for (uint8_t col = 0; col < COLS; ++col)
    {
      const uint8_t c = _text[row][col];
      if (c == 0) Serial.print('^');
      else if (c == 1) Serial.print('v');
      else if (c == 0xdf) Serial.print('*');
      else if (c < ' ' || c > '~') Serial.print('#');
      else Serial.print((char)c);
    }
    Serial.println('|');
  }
#endif
}
