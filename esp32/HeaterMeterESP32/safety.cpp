// Decides when the blower must stop, and what to warn about.
// outputs.cpp looks after the electrical faults. This file looks after the pit.
#include <Arduino.h>
#include <esp_system.h>
#include "hmcore.h"
#include "econfig.h"
#include "outputs.h"
#include "safety.h"

#define PROBE_GOOD_SECS     10   // of readings before the blower may run
#define DROPOUT_SECS        60
#define NO_PROBE_QUIET_SECS 120  // after power-up, to let the user plug one in
#define OVER_TEMP_SECS      3
#define RISE_C              3.0f // counts as the pit responding
#define SETTLE_SECS         300  // at first the pit may still get colder, for example from cold meat
#define HOT_C               120.0f
#define HOT_EXTRA_SECS      600
#define CHECKED_SECS        7200 // the user looked, so wait this long before asking again
#define DROP_C              28.0f // 50F below the average of the last minute
#define DROP_SECS           600
#define COOLED_C            27.8f // 50F
#define CRASH_WINDOW_SECS   600
#define CHARGER_QUIET_SECS  5
#define RESOUND_MS          300000UL
#define LOG_MAGIC           0x484d4352

#define LIMIT_MIN_C         93   // 200F
#define THERMISTOR_MAX_C    300  // 572F, more than most thermistor probes stand
#define THERMOCOUPLE_MAX_C  480  // 896F. Above 500C a reading is rejected

// Bytes of the settings that the v4.3 doesn't use
#define EEPROM_SAFETY_START 212
#define EEPROM_SAFETY_MAGIC 0x32e5
struct __eeprom_safety
{
  uint16_t magic;
  int16_t tcZero;       // in 1/16 converter counts
  uint16_t limitC[2];   // thermistor, thermocouple
  uint8_t responseMins;
  uint8_t stopped;      // faults that outlast a power cut
  uint8_t reached;      // the pit has been at the set temperature during this cook
} __attribute__((packed));
static_assert(EEPROM_SAFETY_START >= 64 + TEMP_COUNT * sizeof(__eeprom_probe)
  && EEPROM_SAFETY_START + sizeof(__eeprom_safety) <= 256, "Safety settings don't fit");

static __eeprom_safety config = { EEPROM_SAFETY_MAGIC, 0, { 288, 400 }, 20, 0, 0 }; // 550F, 752F

RTC_NOINIT_ATTR SafetyCrashLog safetyCrashLog;

#define FBIT(fault) (1U << (fault))
#define STOPS_OUTPUT (FBIT(FAULT_OVER_TEMP) | FBIT(FAULT_CRASHES) | FBIT(FAULT_NO_PROBE) \
  | FBIT(FAULT_NO_RESPONSE) | FBIT(FAULT_PIT_DROP) | FBIT(FAULT_PIT_COOLED))
#define SAVED (FBIT(FAULT_OVER_TEMP) | FBIT(FAULT_CRASHES))

static unsigned int faults = FBIT(FAULT_NO_PROBE); // until the probe has proven itself
static unsigned int silenced;
static unsigned long silencedAt;
static uint32_t seconds;        // since power-up

static unsigned char goodSecs;
static unsigned char badSecs = DROPOUT_SECS;
static bool probeWasGood;
static unsigned char overSecs;
static unsigned int chargerSecs;
// Output at 100% and no rise
static bool pushing;
static bool pushFull;
static unsigned int pushSecs;
static unsigned int pushLimit;  // 0 is the normal limit
// A sudden drop
static float average;
static bool dropped;
static float dropFrom, dropLowest;
static unsigned int dropSecs;
static bool resumeChecked;
static bool updating;

static void save(void)
{
  econfig_write_block(&config, (void *)EEPROM_SAFETY_START, sizeof(config));
}

static uint32_t logCheck(const SafetyCrashLog &l)
{
  return ~(l.magic ^ (l.clock * 31) ^ (l.crash[0] * 37) ^ (l.crash[1] * 41) ^ (l.crash[2] * 43));
}

static bool wasCrash(void)
{
  switch (esp_reset_reason())
  {
    case ESP_RST_PANIC:
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT:
    case ESP_RST_BROWNOUT: // a supply that collapses whenever the blower starts
    case ESP_RST_CPU_LOCKUP:
    case ESP_RST_PWR_GLITCH:
      return true;
    default:
      return false;
  }
}

void safetySetup(void)
{
  __eeprom_safety stored = {};
  econfig_read_block(&stored, (void *)EEPROM_SAFETY_START, sizeof(stored));
  if (stored.magic == EEPROM_SAFETY_MAGIC)
    config = stored;
  config.limitC[0] = constrain(config.limitC[0], LIMIT_MIN_C, THERMISTOR_MAX_C);
  config.limitC[1] = constrain(config.limitC[1], LIMIT_MIN_C, THERMOCOUPLE_MAX_C);
  config.responseMins = constrain(config.responseMins, 5, 120);

  SafetyCrashLog &l = safetyCrashLog;
  if (l.magic != LOG_MAGIC || l.check != logCheck(l))
    l = { LOG_MAGIC, 1, { 0, 0, 0 }, 0 };
  if (wasCrash())
  {
    l.crash[2] = l.crash[1];
    l.crash[1] = l.crash[0];
    l.crash[0] = l.clock;
    if (l.crash[2] != 0 && l.clock - l.crash[2] <= CRASH_WINDOW_SECS)
    {
      config.stopped |= FBIT(FAULT_CRASHES);
      save();
      econfig_urgent();
    }
  }
  l.check = logCheck(l);
  faults |= config.stopped & SAVED;
}

static bool isThermocouple(void)
{
  return pid.Probes[TEMP_CTRL]->getProbeType() == PROBETYPE_TC_ANALOG;
}

static float toC(float t)
{
  return pid.getUnits() == 'F' ? (t - 32) * (5.0f / 9.0f) : t;
}

static float fromC(float t)
{
  return pid.getUnits() == 'F' ? t * (9.0f / 5.0f) + 32 : t;
}

static void stop(SafetyFault fault)
{
  faults |= FBIT(fault);
  silenced &= ~FBIT(fault);
  if (FBIT(fault) & SAVED)
  {
    config.stopped |= FBIT(fault);
    save();
    econfig_urgent();
  }
}

static void setFault(SafetyFault fault, bool present)
{
  if (!present)
    silenced &= ~FBIT(fault); // so that it sounds if it comes back
  faults = present ? faults | FBIT(fault) : faults & ~FBIT(fault);
}

static void storeReached(bool reached)
{
  if (config.reached == reached)
    return;
  config.reached = reached;
  save();
}

// True when the one-minute average shows the pit warming up. Normally it has to beat the highest
// level so far. A fire that dips and recovers also gets credit for climbing from its lowest point,
// but only twice: a probe swinging in the wind does that over and over.
struct Rise
{
  float mark, low;
  bool beaten;
  unsigned char credits;

  void begin(void)
  {
    mark = low = average;
    beaten = false;
    credits = 2;
  }

  bool check(unsigned int secs)
  {
    low = min(low, average);
    if (!beaten && secs < SETTLE_SECS)
      mark = min(mark, average);
    if (average > mark + RISE_C)
    {
      begin();
      beaten = true;
      return true;
    }
    if (credits != 0 && average > low + RISE_C)
    {
      --credits;
      low = average;
      return true;
    }
    return false;
  }
};
static Rise pushRise, dropRise;

// At full output the pit must get warmer. If not, the fire is out, the probe isn't in the pit,
// or water on its plug makes it read a steady temperature.
static void checkResponse(float c)
{
  if (pid.getPidOutput() < 100 || pid.isLidOpen() || pid.isDisabled() || safetyBlocksOutput())
  {
    pushing = false;
    return;
  }
  if (!pushing)
  {
    pushing = true;
    pushRise.begin();
    pushFull = false;
    pushSecs = 0;
  }
  else if (pushRise.check(pushSecs))
  {
    pushSecs = 0;
    pushFull = false;
  }
  if (c < HOT_C)
    pushLimit = 0;
  ++pushSecs;
  const unsigned int limit = max(config.responseMins * 60U, pushLimit);
  // A hot pit may only be at the most this blower can do. Ask first, and stop if nobody answers
  if (pushSecs == limit && c >= HOT_C)
    pushFull = true;
  if (pushSecs >= limit + (c >= HOT_C ? HOT_EXTRA_SECS : 0))
  {
    pushing = pushFull = false;
    stop(FAULT_NO_RESPONSE);
  }
}

// An open lid recovers. A probe that fell out, or came off the grate, doesn't
static void checkDrop(float c)
{
  average += (c - average) / 60;
  if (pid.isDisabled())
    dropped = false;
  else if (!dropped && c < average - DROP_C)
  {
    dropped = true;
    dropFrom = average;
    dropLowest = c;
    dropRise.begin();
    dropSecs = 0;
    pushing = false; // the pit starts again from here
  }
  if (!dropped || pid.isLidOpen())
    return;
  dropLowest = min(dropLowest, c);
  // Still getting warmer, if only slowly, so the probe is in the pit
  if (dropRise.check(dropSecs))
    dropSecs = 0;
  const bool nearSet = pid.getPidMode() <= PIDMODE_AUTO_LAST && c > toC(pid.getSetPoint()) - COOLED_C;
  if (nearSet || c > dropLowest + (dropFrom - dropLowest) / 3)
    dropped = false;
  else if (++dropSecs >= DROP_SECS && !safetyBlocksOutput())
  {
    dropped = false;
    stop(FAULT_PIT_DROP);
  }
}

void safetyDoWork(void)
{
  ++seconds;
  ++safetyCrashLog.clock;
  safetyCrashLog.check = logCheck(safetyCrashLog);

  const TempProbe *probe = pid.Probes[TEMP_CTRL];
  const bool wasMissing = safetyHasFault(FAULT_NO_PROBE);
  // In units 'A' the "temperature" is only a converter reading
  const bool good = probe->getProbeType() != PROBETYPE_DISABLED && probe->hasTemperature()
    && (pid.getUnits() == 'F' || pid.getUnits() == 'C');
  const float c = toC(probe->Temperature);

  if (!good)
  {
    goodSecs = overSecs = 0;
    // A loose plug must not restart the checks below, so they only pause for a short dropout
    if (badSecs < DROPOUT_SECS && ++badSecs == DROPOUT_SECS)
      pushing = dropped = false;
    setFault(FAULT_NO_PROBE, true);
  }
  else
  {
    if (goodSecs < PROBE_GOOD_SECS)
      ++goodSecs;
    if (badSecs == DROPOUT_SECS)
      average = c;
    badSecs = 0;
    probeWasGood = probeWasGood || goodSecs == PROBE_GOOD_SECS;

    overSecs = c > config.limitC[isThermocouple()] ? min(overSecs + 1, OVER_TEMP_SECS) : 0;
    if (overSecs == OVER_TEMP_SECS && !safetyHasFault(FAULT_OVER_TEMP))
      stop(FAULT_OVER_TEMP);

    // Once the pit is cool enough, sound again: a button can now restart it
    if (safetyHasFault(FAULT_OVER_TEMP) && goodSecs == PROBE_GOOD_SECS && overSecs == 0)
      silenced &= ~FBIT(FAULT_OVER_TEMP);

    if (goodSecs == PROBE_GOOD_SECS)
    {
      const bool cooled = c < toC(pid.getSetPoint()) - COOLED_C;
      if (!resumeChecked)
      {
        // After a power cut: carry on, unless the fire has probably gone out
        resumeChecked = true;
        if (config.reached && cooled && pid.getPidMode() <= PIDMODE_AUTO_LAST)
          stop(FAULT_PIT_COOLED);
      }
      if (!cooled)
        setFault(FAULT_PIT_COOLED, false);
      setFault(FAULT_NO_PROBE, false);
    }
    if (!wasMissing) // the output is still 0 from the stop
      checkResponse(c);
    checkDrop(c);
  }

  if (pid.isDisabled() || pid.isManualOutputMode())
    storeReached(false);
  else if (pid.isPitTempReached())
    storeReached(true);

  const unsigned char out = outputsFaults();
  setFault(FAULT_CABLE, out & OUTFAULT_CABLE);
  setFault(FAULT_BLOWER, out & OUTFAULT_BLOWER);
  setFault(FAULT_SERVO, out & OUTFAULT_SERVO);
  chargerSecs = out & OUTFAULT_CHARGER ? chargerSecs + 1 : 0;
  setFault(FAULT_CHARGER, chargerSecs > CHARGER_QUIET_SECS);
  setFault(FAULT_SENSOR, (out & OUTFAULT_SENSOR) && seconds > CHARGER_QUIET_SECS);
  setFault(FAULT_NO_BLOWER, out & OUTFAULT_NO_BLOWER);
  setFault(FAULT_STALLED, out & OUTFAULT_STALLED);
}

void safetyUpdating(bool on)
{
  updating = on;
}

bool safetyBlocksOutput(void)
{
  return updating || (faults & STOPS_OUTPUT);
}

bool safetyHasFault(SafetyFault fault)
{
  return faults & FBIT(fault);
}

static unsigned int shownFaults(void)
{
  return faults | (pushFull ? FBIT(FAULT_NO_RESPONSE) : 0);
}

bool safetyIsSounding(void)
{
  if (pid.isDisabled())
    return false;
  unsigned int audible = shownFaults();
  if (!probeWasGood && seconds < NO_PROBE_QUIET_SECS)
    audible &= ~FBIT(FAULT_NO_PROBE);
  if (millis() - silencedAt < RESOUND_MS)
    audible &= ~silenced;
  return audible != 0;
}

void safetyButton(void)
{
  silenced = shownFaults();
  silencedAt = millis();

  if (pushFull || safetyHasFault(FAULT_NO_RESPONSE))
  {
    // Someone has just looked at the grill
    pushLimit = CHECKED_SECS;
    pushing = pushFull = false;
  }
  if (safetyHasFault(FAULT_PIT_COOLED))
    storeReached(false);
  unsigned int clear = FBIT(FAULT_CRASHES) | FBIT(FAULT_NO_RESPONSE) | FBIT(FAULT_PIT_DROP) | FBIT(FAULT_PIT_COOLED);
  if (goodSecs == PROBE_GOOD_SECS && overSecs == 0)
    clear |= FBIT(FAULT_OVER_TEMP);
  if (safetyHasFault(FAULT_CRASHES))
  {
    memset(safetyCrashLog.crash, 0, sizeof(safetyCrashLog.crash));
    safetyCrashLog.check = logCheck(safetyCrashLog);
  }
  faults &= ~clear;
  if (config.stopped & clear)
  {
    config.stopped &= ~clear;
    save();
  }
  outputsRestart();
}

void safetyProbeChanged(void)
{
  goodSecs = overSecs = 0;
  badSecs = DROPOUT_SECS;
  pushing = pushFull = dropped = false;
  setFault(FAULT_NO_PROBE, true);
}

void safetyCookChanged(void)
{
  pushing = pushFull = dropped = false;
  pushLimit = 0;
  storeReached(false);
  resumeChecked = true;
}

static const struct { char line1[17]; char line2[17]; } TEXT[FAULT_COUNT] = {
  { "PIT IS TOO HOT", "Blower stopped" },
  { "KEPT RESTARTING", "Blower stopped" },
  { "NO PIT PROBE", "Blower stopped" },
  { "PIT NOT HEATING", "See fire, probe" },
  { "PIT TEMP DROPPED", "See lid, probe" },
  { "PIT HAS COOLED", "Check the fire" },
  { "CABLE FAULT", "Unplug damper" },
  { "BLOWER FAULT", "Check its cable" },
  { "DAMPER FAULT", "Check its cable" },
  { "CHARGER TOO WEAK", "Use 45W USB-C" },
  { "CURRENT SENSOR", "Damper is off" },
  { "NO BLOWER FOUND", "Check its cable" },
  { "BLOWER IS STUCK", "Check the fan" },
};

// These wait for a button
#define NEEDS_BUTTON (FBIT(FAULT_OVER_TEMP) | FBIT(FAULT_CRASHES) | FBIT(FAULT_NO_RESPONSE) \
  | FBIT(FAULT_PIT_DROP) | FBIT(FAULT_PIT_COOLED) | FBIT(FAULT_BLOWER) | FBIT(FAULT_SERVO))

bool safetyNeedsButton(void)
{
  const unsigned int shown = shownFaults();
  return shown & -shown & NEEDS_BUTTON; // the lowest bit is the one shown
}

bool safetyText(char *line1, char *line2, bool mayPrompt)
{
  const unsigned int shown = shownFaults();
  for (unsigned char i = 0; i < FAULT_COUNT; ++i)
    if (shown & FBIT(i))
    {
      const bool prompt = mayPrompt && (FBIT(i) & NEEDS_BUTTON) && seconds % 4 >= 2;
      snprintf(line1, 17, "%-16s", TEXT[i].line1);
      snprintf(line2, 17, "%-16s", prompt ? "Press to restart" : TEXT[i].line2);
      return true;
    }
  return false;
}

static unsigned int reported;

// HMSF,faults as bits in the order of SafetyFault,sounding,text,pit limit,minutes,thermocouple zero
void safetyReport(void)
{
  char line1[17] = "", line2[17];
  safetyText(line1, line2);
  for (int i = 15; i >= 0 && (line1[i] == ' ' || line1[i] == '\0'); --i)
    line1[i] = '\0';
  reported = shownFaults() | (safetyIsSounding() ? 0x80000000U : 0);
  print_P(PSTR("HMSF" CSV_DELIMITER));
  SerialX.print(shownFaults(), DEC);
  Serial_csv();
  SerialX.print(safetyIsSounding() ? 1 : 0, DEC);
  Serial_csv();
  SerialX.print(line1);
  Serial_csv();
  SerialX.print(safetyPitLimit(), DEC);
  Serial_csv();
  SerialX.print(config.responseMins, DEC);
  Serial_csv();
  SerialX.print(safetyThermocoupleZero(), 2);
  Serial_nl();
}

void safetyReportIfChanged(void)
{
  if (reported != (shownFaults() | (safetyIsSounding() ? 0x80000000U : 0)))
    safetyReport();
}

void safetyStoreParam(unsigned char idx, int val)
{
  const bool tc = isThermocouple();
  if (idx == 0)
    config.limitC[tc] = constrain((int)lround(toC(constrain(val, 0, 2000))), LIMIT_MIN_C,
      tc ? THERMOCOUPLE_MAX_C : THERMISTOR_MAX_C);
  else if (idx == 1)
    config.responseMins = constrain(val, 5, 120);
  save();
}

int safetyPitLimit(void)
{
  return lround(fromC(config.limitC[isThermocouple()]));
}

int safetyResponseMinutes(void)
{
  return config.responseMins;
}

int safetySetPointMax(void)
{
  // Leave room, so that reaching the set temperature never looks like a runaway fire
  return fromC(config.limitC[isThermocouple()] - 15);
}

float safetyThermocoupleZero(void)
{
  return config.tcZero / 16.0f;
}

void safetyStoreThermocoupleZero(float counts)
{
  config.tcZero = lround(counts * 16);
  save();
}
