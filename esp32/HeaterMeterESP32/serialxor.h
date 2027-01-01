// HeaterMeter Copyright 2016 Bryan Mayland <bmayland@capnbry.net>
#ifndef __SERIALXOR_H__
#define __SERIALXOR_H__

#include "Arduino.h"

class SerialXorChecksum : public Print
{
public:
  using Print::write;
  virtual size_t write(uint8_t ch)
  {
    if (!_preambleSent)
    {
      _preambleSent = true;
      _xsum = 0;
      put('$');
    }
    _xsum ^= ch;
    put(ch);
    return 1;
  }
  
  void nl(void)
  {
    put('*');
    hexwrite(_xsum / 16);
    hexwrite(_xsum % 16);
    put('\n');
    flushLine();
    _preambleSent = false;
  }
  
private:
  boolean _preambleSent;
  uint8_t _xsum;
  // The ESP32's driver needs 32 bytes of memory for each write, so give it whole lines
  uint8_t _line[128];
  uint8_t _length;

  void flushLine(void)
  {
    Serial.write(_line, _length);
    _length = 0;
  }

  void put(uint8_t ch)
  {
    _line[_length++] = ch;
    if (_length == sizeof(_line))
      flushLine();
  }

  void hexwrite(uint8_t val)
  {
    put(val < 10 ? val + '0' : val + 'A' - 10);
  }
};

extern SerialXorChecksum SerialX;
#endif /* __SERIALXOR_H__ */
