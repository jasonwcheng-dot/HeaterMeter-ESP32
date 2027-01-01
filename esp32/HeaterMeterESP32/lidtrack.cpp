// Follows LinkMeter's peaks.lua, copyright Bryan Mayland, MIT License.
#include "lidtrack.h"

#define LOG_SIZE 180 // of the pit temperature every 10 seconds

enum Mode { NONE, UNPLUG, STARTUP, NORMAL, LID, RECOVER };
enum Track { NOT_TRACKING, AWAITING_LOW, AWAITING_HIGH };

static Mode mode;
static Track track;
static bool haveSetPoint;
static int lastSetPoint; // -1 is manual mode
static float pitLog[LOG_SIZE];
static unsigned char logged;
static int trend;
static float peak, low;  // the turning point being watched, and the last low one
static bool haveLow;
static float scale, trendLimit, unit; // limits grow with the set temperature

static void addToLog(float t)
{
  if (logged == LOG_SIZE)
  {
    for (unsigned char i = 1; i < LOG_SIZE; ++i)
      pitLog[i - 1] = pitLog[i];
    --logged;
  }
  pitLog[logged++] = t;
}

static void changeMode(Mode next, bool celsius)
{
  if (next == UNPLUG)
  {
    track = NOT_TRACKING;
    haveSetPoint = haveLow = false;
    logged = 0;
    trend = 0;
    unit = 1;
    scale = 0.1f;
  }
  else if (next == STARTUP)
  {
    logged = 0;
    unit = celsius && lastSetPoint >= 0 ? 5 / 9.0f : 1;
    const float f = celsius ? lastSetPoint * 1.8f + 32 : lastSetPoint;
    scale = lastSetPoint < 0 || f < 250 ? 0.1f : f > 500 ? 0.4f : 0.3f * (f - 250) / 250 + 0.1f;
  }
  else
    track = next == LID ? AWAITING_LOW : NOT_TRACKING;
  // The temperature moves more while the lid is open
  trendLimit = (next == LID ? 50 : 10) * unit * scale;
  mode = next;
}

static void findPeaks(float t)
{
  int next = 0;
  for (unsigned char i = logged; i-- != 0 && next == 0; )
    next = t - pitLog[i] > trendLimit ? 1 : t - pitLog[i] < -trendLimit ? -1 : 0;
  if (!haveLow)
  {
    haveLow = true;
    low = t;
  }
  if (trend == 0)
  {
    if (next != 0)
    {
      trend = next;
      peak = t;
    }
  }
  else if (trend > 0 ? t > peak : t < peak)
    peak = t;
  else if (next == -trend)
  {
    if (trend < 0)
    {
      low = peak;
      if (track == AWAITING_LOW)
        track = AWAITING_HIGH;
    }
    // The log starts again from the newest reading and this peak
    if (logged != 0)
      pitLog[0] = pitLog[logged - 1];
    logged = logged != 0;
    pitLog[logged++] = peak;
    trend = next;
  }
}

LidTrackAdvice lidTrack(int32_t now, bool off, bool manual, int setPoint, float pit, bool lidOpen, bool celsius)
{
  const int sp = manual ? -1 : setPoint;
  Mode next = mode;
  bool force = false;
  if (off)
    next = UNPLUG;
  else if (!haveSetPoint || sp != lastSetPoint)
  {
    next = STARTUP;
    force = haveSetPoint = true;
    lastSetPoint = sp;
  }
  else if (lidOpen)
    next = LID;
  else if (manual || sp <= pit)
    next = NORMAL;
  else if (mode == LID)
    next = RECOVER;
  if (next != mode || force)
    changeMode(next, celsius);
  if (mode == UNPLUG)
    return LID_KEEP;

  const int phase = now % 10;
  if (phase == 0)
    addToLog(pit);
  findPeaks(pit);
  if (manual || logged < 2)
    return LID_KEEP;
  // Against the temperature 10 seconds ago, which is between the last two in the log
  const float before = (pitLog[logged - 2] * (10 - phase) + pitLog[logged - 1] * phase) / 10;
  const float perSecond = (pit - before) / 10;
  if (mode == NORMAL && perSecond < -5 * unit * scale && pit < sp)
    return LID_OPENED;
  // Back up by 20F and hardly rising any more: the lid is closed and the pit has recovered
  if (track == AWAITING_HIGH && pit - low > 20 * unit && perSecond > 0 && perSecond < 0.1f * unit)
  {
    track = NOT_TRACKING;
    return LID_CLOSED;
  }
  return LID_KEEP;
}
