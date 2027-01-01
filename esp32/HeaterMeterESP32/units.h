// Converts stored whole-degree settings between °F and °C.
#ifndef __UNITS_H__
#define __UNITS_H__

#include <math.h>

// Remembers the last conversion, so that changing the units there and back gives the same number
struct UnitConverter
{
  int from, to;
  bool used, wasToC;

  // isOffset is for differences, such as a probe offset. The sign of an alarm limit is its on/off
  // switch, so only its size changes.
  int convert(int v, bool toC, bool isOffset)
  {
    int x;
    if (used && v == to && toC != wasToC)
      x = from;
    else if (isOffset)
      x = lroundf(toC ? v / 1.8f : v * 1.8f);
    else
    {
      const int size = v < 0 ? -v : v;
      x = lroundf(toC ? (size - 32) / 1.8f : size * 1.8f + 32);
      if (v != 0 && x < 1)
        x = 1;
      if (v < 0)
        x = -x;
    }
    from = v;
    to = x;
    used = true;
    wasToC = toC;
    return x;
  }
};

#endif /* __UNITS_H__ */
