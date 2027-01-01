// Type K thermocouple conversion, with the coefficients of NIST Monograph 175 (ITS-90).
#include <math.h>
#include "thermocouple.h"

static double poly(const double *c, int n, double x)
{
  double y = 0;
  while (n--)
    y = y * x + c[n];
  return y;
}
#define POLY(c, x) poly(c, sizeof(c) / sizeof(c[0]), x)

float typeKMillivolts(float t)
{
  static const double below[] = { 0, 0.394501280250e-1, 0.236223735980e-4, -0.328589067840e-6,
    -0.499048287770e-8, -0.675090591730e-10, -0.574103274280e-12, -0.310888728940e-14,
    -0.104516093650e-16, -0.198892668780e-19, -0.163226974860e-22 };
  static const double above[] = { -0.176004136860e-1, 0.389212049750e-1, 0.185587700320e-4,
    -0.994575928740e-7, 0.318409457190e-9, -0.560728448890e-12, 0.560750590590e-15,
    -0.320207200030e-18, 0.971511471520e-22, -0.121047212750e-25 };
  if (t < 0)
    return POLY(below, t);
  const double d = t - 126.9686;
  return POLY(above, t) + 0.118597600000 * exp(-0.118343200000e-3 * d * d);
}

float typeKCelsius(float mv)
{
  static const double low[] = { 0, 2.5173462e1, -1.1662878, -1.0833638, -8.9773540e-1,
    -3.7342377e-1, -8.6632643e-2, -1.0450598e-2, -5.1920577e-4 };
  static const double middle[] = { 0, 2.508355e1, 7.860106e-2, -2.503131e-1, 8.315270e-2,
    -1.228034e-2, 9.804036e-4, -4.413030e-5, 1.057734e-6, -1.052755e-8 };
  static const double high[] = { -1.318058e2, 4.830222e1, -1.646031, 5.464731e-2,
    -9.650715e-4, 8.802193e-6, -3.110810e-8 };
  if (mv < 0)
    return POLY(low, mv);
  return mv < 20.644f ? POLY(middle, mv) : POLY(high, mv);
}
