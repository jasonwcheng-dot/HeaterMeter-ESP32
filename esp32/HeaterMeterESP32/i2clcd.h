// 16x2 character screen on a PCF8574 I2C board, with the calls HeaterMeter's menus use.
#ifndef __I2CLCD_H__
#define __I2CLCD_H__

#include <Arduino.h>

class I2cLcd : public Print
{
public:
  // Looks for the screen. Without one, everything still works on the serial port.
  bool begin(void);
  // Sends characters that changed since the last call
  void doWork(void);

  void clear(void);
  void home(void) { setCursor(0, 0); }
  void setCursor(uint8_t col, uint8_t row) { _col = col; _row = row; }
  using Print::write;
  size_t write(uint8_t c) override;
  void write_P(const char *p, uint8_t len) { while (len--) write((uint8_t)pgm_read_byte(p++)); }
  void createChar_P(uint8_t location, const char *p);
  void blink(void) { _blink = true; }
  void noBlink(void) { _blink = false; }

  uint8_t getBacklight(void) const { return _backlight; }
  // Common I2C boards can only switch the light: 0% is off, anything else is on
  void setBacklight(uint8_t v, bool store);

private:
  static const uint8_t COLS = 16, ROWS = 2;
  uint8_t _addr = 0;
  uint8_t _light = 0x08, _lightShown = 0xff;
  uint8_t _backlight = 0;
  uint8_t _col = 0, _row = 0;
  bool _blink = false, _blinkShown = false;
  uint8_t _text[ROWS][COLS];
  uint8_t _shown[ROWS][COLS];
  uint8_t _mirrored[ROWS][COLS];
  uint8_t _glyphs[8][8] = {};
  uint8_t _glyphsChanged = 0;
  unsigned long _lastStart = 0;

  bool probe(void);
  void start(void);
  void sendNibble(uint8_t nibble);
  void send(uint8_t value, uint8_t rs);
  void mirror(void);
};

#endif /* __I2CLCD_H__ */
