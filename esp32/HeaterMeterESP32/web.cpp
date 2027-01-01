// The temperature log, ramp mode, alarm actions, and the answers for the web page.
// Ramp mode and the settings follow LinkMeter, copyright Bryan Mayland, MIT License.
#include <Arduino.h>
#include <Preferences.h>
#include <esp_random.h>
#include <stdarg.h>
#include "hmcore.h"
#include "hmmenus.h"
#include "lidtrack.h"
#include "notify.h"
#include "safety.h"
#include "units.h"
#include "web.h"
#include "wifi_setup.h"

#define SETTINGS_MAGIC 0x4857
#define ALARM_COUNT    (TEMP_COUNT * 2)
#define RAMP_SECS      60
#define RATE_ROWS      40 // the temperature rise per hour comes from the last 20 minutes
#define RATE_ROWS_MIN  10

// Settings that LinkMeter kept on the Raspberry Pi
static struct Settings
{
  uint16_t magic;
  char apiKey[33];
  uint8_t ramp;
  uint8_t rampWatch;     // a bit for each food probe, 1 to 3
  uint8_t lidTrack;      // 1 is on. Was unused before, so it can hold anything else
  int16_t rampTrigger;
  int16_t rampTarget;
  int16_t rampStart;     // set temperature before the ramp, 0 when it hasn't started
  char alarmSet[ALARM_COUNT][6]; // new setpoint when an alarm starts, empty for none
  uint8_t alarmAction[ALARM_COUNT];
  char units;            // of the temperatures above
} settings;
enum { ACTION_RING, ACTION_SILENCE, ACTION_DISABLE };

static Preferences prefs;
static bool settingsChanged;
static WebRow rows[WEB_ROWS];
static uint32_t rowEnd;
static uint32_t rowCount;
static int32_t uptime;
static int rampLast;
static unsigned char rampWait;
static bool wasRinging[ALARM_COUNT];
static bool zeroFailed;

// ---------- text

void WebText::add(const char *format, ...)
{
  va_list args;
  va_start(args, format);
  const int n = vsnprintf(buf + len, size - len, format, args);
  va_end(args);
  if (n < 0 || (size_t)n >= size - len)
  {
    ok = false;
    buf[len] = '\0';
  }
  else
    len += n;
}

void WebText::addString(const char *s)
{
  add("\"");
  for (; *s; ++s)
  {
    const unsigned char c = *s;
    if (c == '"' || c == '\\')
      add("\\%c", c);
    else if (c < ' ' || c > '~') // names typed in other alphabets stay as their bytes
      add(c < ' ' || c == 0x7f ? "\\u%04x" : "%c", c);
    else
      add("%c", c);
  }
  add("\"");
}

static unsigned char hexValue(char c)
{
  return c >= '0' && c <= '9' ? c - '0' : (c | 0x20) >= 'a' && (c | 0x20) <= 'f' ? (c | 0x20) - 'a' + 10 : 255;
}

bool webDecode(const char *from, size_t length, char *to, size_t size)
{
  const char *const end = from + length;
  size_t n = 0;
  while (from < end)
  {
    char c = *from++;
    if (c == '+')
      c = ' ';
    else if (c == '%' && end - from >= 2 && hexValue(from[0]) < 16 && hexValue(from[1]) < 16)
    {
      c = hexValue(from[0]) * 16 + hexValue(from[1]);
      from += 2;
    }
    if (c == '\0' || n + 1 >= size)
      return false;
    to[n++] = c;
  }
  to[n] = '\0';
  return true;
}

// ---------- jobs from the web server's task

static SemaphoreHandle_t jobDone;
static void (*volatile job)(void *);
static void *volatile jobArg;

static bool holdRows;

bool webRun(void (*f)(void *), void *arg)
{
  xSemaphoreTake(jobDone, 0);
  controlLock();
  jobArg = arg;
  job = f;
  controlUnlock();
  if (xSemaphoreTake(jobDone, pdMS_TO_TICKS(3000)) == pdTRUE)
    return true;
  controlLock(); // take it back, unless it has just been done
  const bool done = job == NULL;
  job = NULL;
  controlUnlock();
  return done;
}

// ---------- log

uint32_t webRowFirst(void) { return rowEnd - rowCount; }
uint32_t webRowEnd(void) { return rowEnd; }
const WebRow &webRow(uint32_t number) { return rows[number % WEB_ROWS]; }
int32_t webUptime(void) { return uptime; }
void webRowsClear(void) { rowCount = 0; }
void webRowsHold(bool hold) { holdRows = hold; }

void webRowAdd(const WebRow &row)
{
  rows[rowEnd % WEB_ROWS] = row;
  ++rowEnd;
  rowCount = min(rowCount + 1, (uint32_t)WEB_ROWS);
}

static bool isCelsius(void)
{
  return pid.getUnits() == 'C';
}

static bool isTemperature(void)
{
  return isCelsius() || pid.getUnits() == 'F';
}

static int16_t toRow(float t)
{
  const float f = isCelsius() ? t * 1.8f + 32 : t;
  return constrain(lroundf(f * 10), -32000, 32000);
}

static void logRow(void)
{
  if (holdRows)
    return;
  WebRow r;
  r.time = uptime;
  r.set = pid.isDisabled() || !isTemperature() ? ROW_NONE
    : pid.isManualOutputMode() ? ROW_MANUAL : toRow(pid.getSetPoint());
  for (unsigned char i = 0; i < TEMP_COUNT; ++i)
    r.temp[i] = pid.Probes[i]->hasTemperature() && isTemperature() ? toRow(pid.Probes[i]->Temperature) : ROW_NONE;
  r.out = pid.isLidOpen() ? -1 : pid.getPidOutput();
  r.fan = pid.getFanPct();
  r.servo = pid.getServoPct();
  webRowAdd(r);
}

static void rowTemperature(WebText &out, int16_t t, bool celsius)
{
  if (t == ROW_NONE)
    out.add(",null");
  else if (t == ROW_MANUAL)
    out.add(",0");
  else
    out.add(",%.1f", celsius ? (t / 10.0f - 32) / 1.8f : t / 10.0f);
}

void webRowText(WebText &out, const WebRow &r, int32_t timeOffset, bool celsius)
{
  out.add("[%ld", (long)(r.time + timeOffset));
  rowTemperature(out, r.set, celsius);
  for (int16_t t : r.temp)
    rowTemperature(out, t, celsius);
  out.add(",%d,%d,%d]", r.out, r.fan, r.servo);
}

// Degrees per hour. False until there are 5 minutes of readings.
static bool risePerHour(unsigned char probe, float *rate)
{
  if (rowCount < RATE_ROWS_MIN)
    return false;
  const WebRow &last = webRow(rowEnd - 1);
  for (uint32_t n = min(rowCount, (uint32_t)RATE_ROWS); n >= RATE_ROWS_MIN; --n)
  {
    const WebRow &first = webRow(rowEnd - n);
    // A probe plugged in during this time starts from its first reading
    if (first.temp[probe] == ROW_NONE || last.temp[probe] == ROW_NONE || last.time <= first.time)
      continue;
    *rate = (last.temp[probe] - first.temp[probe]) * 360.0f / (last.time - first.time);
    if (isCelsius())
      *rate /= 1.8f;
    return true;
  }
  return false;
}

// ---------- settings

static void newApiKey(void)
{
  for (unsigned char i = 0; i < 32; ++i)
    settings.apiKey[i] = "0123456789abcdef"[esp_random() & 15];
  settings.apiKey[32] = '\0';
}

void webSetup(void)
{
  jobDone = xSemaphoreCreateBinary();
  notifySetup();
  prefs.begin("web", false);
  if (prefs.getBytesLength("settings") == sizeof(settings))
    prefs.getBytes("settings", &settings, sizeof(settings));
  if (settings.magic != SETTINGS_MAGIC)
  {
    memset(&settings, 0, sizeof(settings));
    settings.magic = SETTINGS_MAGIC;
    settings.rampWatch = bit(1);
    settings.rampTrigger = 180;
    settings.rampTarget = 205;
    settings.units = 'F';
    // The key stays empty, which never matches, until the radio runs and can supply real randomness
  }
}

// Keeps this file's temperatures at the same heat when the units change, also from the serial port
static void followUnits(void)
{
  static UnitConverter kept[3 + ALARM_COUNT];
  if (!isTemperature() || settings.units == pid.getUnits())
    return;
  const bool toC = isCelsius();
  settings.units = pid.getUnits();
  settings.rampTrigger = kept[0].convert(settings.rampTrigger, toC, false);
  settings.rampTarget = kept[1].convert(settings.rampTarget, toC, false);
  if (settings.rampStart != 0)
  {
    settings.rampStart = kept[2].convert(settings.rampStart, toC, false);
    rampLast = pid.getSetPoint();
  }
  for (unsigned char i = 0; i < ALARM_COUNT; ++i)
  {
    char *s = settings.alarmSet[i];
    if (*s >= '0' && *s <= '9' && strchr(s, '%') == NULL)
      snprintf(s, sizeof(settings.alarmSet[i]), "%d", kept[3 + i].convert(atoi(s), toC, false));
  }
  settingsChanged = true;
}

// Sends one setting to the code that also handles the serial port
static void __attribute__((format(printf, 1, 2))) command(const char *format, ...)
{
  char line[200] = ""; // names are copied with a fixed length, so the rest must be zeros
  va_list args;
  va_start(args, format);
  vsnprintf(line, sizeof(line), format, args);
  va_end(args);
  hmcoreCommand(line);
}

// Item number idx of a group, such as 80 for the second item: set?fn=,80
static void groupItem(const char *group, unsigned char idx, const char *value)
{
  command("set?%s=%.*s%s", group, idx, ",,,,,,,,", value);
}

static bool isNumber(const char *s)
{
  char *end;
  const double v = strtod(s, &end);
  return end != s && *end == '\0' && isfinite(v) && fabs(v) < 1e7;
}

// Off, 225, 225F, 40% or -40. False if it's none of these.
static bool parseSetPoint(const char *s, char *out, size_t size)
{
  const size_t n = strlen(s);
  char number[12];
  if ((*s | 0x20) == 'o')
  {
    if (strcasecmp(s, "o") != 0 && strcasecmp(s, "off") != 0)
      return false;
    snprintf(out, size, "O");
    return true;
  }
  if (n == 0 || n >= sizeof(number))
    return false;
  strcpy(number, s);
  char unit = toupper(number[n - 1]);
  if (strchr("%CFAR", unit) != NULL)
    number[n - 1] = '\0';
  else
    unit = '\0';
  for (char *end = number + strlen(number); end > number && end[-1] == ' '; )
    *--end = '\0';
  if (!isNumber(number))
    return false;
  const int v = lround(atof(number));
  if (unit == '%' || number[0] == '-')
    snprintf(out, size, "-%d", min(abs(v), 100));
  else if (unit == 'A' || unit == 'R')
    snprintf(out, size, "0%c", unit);
  else
    snprintf(out, size, "%d%c", v, unit != '\0' ? unit : settings.units);
  return true;
}

static void setSetPoint(const char *text)
{
  char sp[12];
  if (!parseSetPoint(text, sp, sizeof(sp)))
    return;
  if (sp[0] == '0') // engineering units, which would also set 0%
    command("set?sp=%c", sp[1]);
  else
    command("set?sp=%s", sp);
}

static void setOutputFlag(unsigned char mask, unsigned char bits)
{
  char value[4];
  snprintf(value, sizeof(value), "%d", (pid.getOutputFlags() & ~mask) | (bits & mask));
  groupItem("fn", 4, value);
}

static void setLed(unsigned char led, unsigned char mask, unsigned char bits)
{
  char value[4];
  snprintf(value, sizeof(value), "%d", (hmcoreLedConf(led) & ~mask) | (bits & mask));
  groupItem("lb", 2 + led, value);
}

static bool startsWith(const char *s, const char *with)
{
  return strncmp(s, with, strlen(with)) == 0;
}

// The groups of the original format
static bool isOriginal(const char *key)
{
  static const char *const KEYS[] = { "u", "sp", "pidp", "pidi", "pidd", "pn0", "pn1", "pn2", "pn3",
    "pc0", "pc1", "pc2", "pc3", "po", "ld", "lb", "fn", "al", "ot" };
  for (const char *k : KEYS)
    if (strcmp(key, k) == 0)
      return true;
  return strcmp(key, "lm_lidtrack_enabled") == 0 || strcmp(key, "apikey") == 0;
}

static const struct { const char *key; const char *group; unsigned char idx; } ITEMS[] = {
  { "lb", "lb", 0 }, { "lbn", "lb", 1 }, { "lo", "ld", 0 }, { "ld", "ld", 1 }, { "lid", "ld", 2 },
  { "fmin", "fn", 0 }, { "fmax", "fn", 1 }, { "smin", "fn", 2 }, { "smax", "fn", 3 },
  { "fsmax", "fn", 5 }, { "fflor", "fn", 6 }, { "sceil", "fn", 7 }, { "otl", "ot", 0 }, { "otm", "ot", 1 },
};

// One setting, as the web page names it. With apply false it only checks the name and value.
static bool setItem(const char *key, const char *value, bool apply)
{
  for (const auto &item : ITEMS)
    if (strcmp(key, item.key) == 0)
    {
      if (!isNumber(value))
        return false;
      if (apply)
        groupItem(item.group, item.idx, value);
      return true;
    }

  if (notifyMaxLength(key) != 0)
    return notifySet(key, value, apply);

  const size_t n = strlen(key);
  const char last = n != 0 ? key[n - 1] : '\0';
  const unsigned char probe = last - '0';
  if (strcmp(key, "u") == 0)
  {
    if (strcmp(value, "F") != 0 && strcmp(value, "C") != 0)
      return false;
    if (apply)
      command("set?sp=%s", value);
  }
  else if (strcmp(key, "sp") == 0)
  {
    char sp[12];
    if (!parseSetPoint(value, sp, sizeof(sp)))
      return false;
    if (apply)
      setSetPoint(value);
  }
  else if (n == 4 && startsWith(key, "pid") && strchr("pid", last) != NULL)
  {
    if (!isNumber(value))
      return false;
    if (apply)
      command("set?%s=%s", key, value);
  }
  else if (strcmp(key, "oflag0") == 0 || strcmp(key, "oflag1") == 0
    || strcmp(key, "oflag4") == 0 || strcmp(key, "oflag5") == 0)
  {
    if (!isNumber(value))
      return false;
    if (apply)
      setOutputFlag(last == '5' ? 0x60 : bit(probe), last == '5' || last == '4' ? atoi(value) : atoi(value) != 0 ? 3 : 0);
  }
  else if (strcmp(key, "lm_lid_method") == 0)
  {
    // None, the original threshold, or LidTrack
    if (strlen(value) != 1 || value[0] < '0' || value[0] > '2')
      return false;
    if (apply)
      settings.lidTrack = value[0] == '2';
    if (apply && (value[0] != '1' || pid.LidOpenOffset == 0))
      groupItem("ld", 0, value[0] != '1' ? "0" : "6");
  }
  else if (strcmp(key, "silence") == 0)
  {
    if (apply && pid.getAlarmId() != ALARM_ID_NONE)
      silenceRingingAlarm();
  }
  else if (strcmp(key, "tz") == 0)
  {
    // The thermocouple's zero. The next status says whether it worked.
    if (apply)
      zeroFailed = !thermocoupleZero();
  }
  else if (strcmp(key, "apikey") == 0)
  {
    if (strlen(value) < 16 || strlen(value) > 32 || strspn(value, "0123456789abcdefABCDEF") != strlen(value))
      return false;
    if (apply)
      strcpy(settings.apiKey, value);
  }
  else if (strcmp(key, "ramp") == 0)
  {
    if (apply)
    {
      settings.ramp = value[0] == '1';
      settings.rampStart = 0;
    }
  }
  else if (strcmp(key, "rampwatch") == 0)
  {
    unsigned char watch = 0;
    for (const char *c = value; *c; ++c)
      if (*c >= '1' && *c <= '3')
        watch |= bit(*c - '0');
      else if (*c != ',')
        return false;
    if (apply)
      settings.rampWatch = watch;
  }
  else if (strcmp(key, "ramptrigger") == 0 || strcmp(key, "ramptarget") == 0)
  {
    if (!isNumber(value) || atoi(value) < 0 || atoi(value) > 1000)
      return false;
    if (apply)
      (key[5] == 'r' ? settings.rampTrigger : settings.rampTarget) = atoi(value);
  }
  else if (probe < 3 && (strcmp(key, "le0") == 0 || strcmp(key, "le1") == 0 || strcmp(key, "le2") == 0))
  {
    if (apply)
      setLed(probe, 0x7f, atoi(value));
  }
  else if (probe < TEMP_COUNT && n == 3)
  {
    const bool isName = startsWith(key, "pn");
    if (!isName && !isNumber(value))
      return false;
    if (isName)
    {
      if (value[0] == '\0')
        return false;
      if (apply)
      {
        char name[PROBE_NAME_SIZE] = "";
        snprintf(name, sizeof(name), "%s", value);
        for (char *c = name; *c; ++c)
          if (*c < ' ' || *c > '~' || *c == ',') // the screen and the serial reports can't show these
            *c = ' ';
        command("set?pn%d=%s", probe, name);
      }
    }
    else if (startsWith(key, "po"))
    {
      if (apply)
        groupItem("po", probe, value);
    }
    else if (startsWith(key, "pt"))
    {
      if (apply)
        command("set?pc%d=,,,,%s", probe, value);
    }
    else
      return false;
  }
  else if (probe < TEMP_COUNT && n == 4 && startsWith(key, "pc") && strchr("abcr", key[2]) != NULL)
  {
    if (!isNumber(value))
      return false;
    if (apply)
      command("set?pc%d=%.*s%s", probe, key[2] == 'r' ? 3 : key[2] - 'a', ",,,", value);
  }
  else if (probe < 3 && n == 4 && startsWith(key, "lei"))
  {
    if (apply)
      setLed(probe, 0x80, atoi(value) ? 0x80 : 0);
  }
  else if (probe < TEMP_COUNT && n == 5 && (startsWith(key, "pall") || startsWith(key, "palh")))
  {
    if (!isNumber(value))
      return false;
    if (apply)
      groupItem("al", probe * 2 + (key[3] == 'h'), value);
  }
  else if (probe < TEMP_COUNT && n == 4 && (key[2] == 'L' || key[2] == 'H')
    && (startsWith(key, "sp") || startsWith(key, "ra")))
  {
    const unsigned char id = probe * 2 + (key[2] == 'H');
    char sp[12];
    if (key[0] == 'r')
    {
      if (strlen(value) != 1 || value[0] < '0' || value[0] > '2')
        return false;
      if (apply)
        settings.alarmAction[id] = value[0] - '0';
    }
    else
    {
      const bool given = value[0] != '\0';
      if (given && (!parseSetPoint(value, sp, sizeof(sp)) || sp[0] == '0' || strlen(value) >= sizeof(settings.alarmSet[id])))
        return false;
      if (apply)
      {
        strcpy(settings.alarmSet[id], value);
        const char unit = given ? sp[strlen(sp) - 1] : '\0';
        if (unit == 'C' || unit == 'F') // kept in the current units, which followUnits() converts
        {
          UnitConverter u = {};
          const int v = unit == settings.units ? atoi(sp) : u.convert(atoi(sp), unit == 'F', false);
          snprintf(settings.alarmSet[id], sizeof(settings.alarmSet[id]), "%d", v);
        }
      }
    }
  }
  else
    return false;
  return true;
}

// The first one sets the units, so that the other numbers mean what they say
static int setOrder(const char *key)
{
  return strcmp(key, "u") == 0 ? 0 : strcmp(key, "sp") == 0 ? 1 : 2;
}

static bool setOriginal(const char *key, const char *value, bool apply)
{
  if (strcmp(key, "u") == 0 || strcmp(key, "sp") == 0 || startsWith(key, "pid") || startsWith(key, "pn"))
    return setItem(key, value, apply);
  if (!isOriginal(key))
    return false;
  if (strspn(value, "0123456789.,-+eE") != strlen(value) && strcmp(key, "apikey") != 0)
    return false;
  if (apply && strcmp(key, "lm_lidtrack_enabled") == 0)
    settings.lidTrack = atoi(value) != 0;
  if (apply && startsWith(key, "pc"))
    command("set?%s=%s", key, value);
  else if (apply && strlen(key) == 2)
    command("set?%s=%s", key, value);
  return true;
}

bool webSet(char *query, bool original)
{
  struct { char *key; char *value; } items[120];
  unsigned char count = 0;
  for (char *rest = query; *rest; )
  {
    char *item = rest;
    rest += strcspn(rest, "&");
    if (*rest)
      *rest++ = '\0';
    char *value = strchr(item, '=');
    if (value == NULL || count == sizeof(items) / sizeof(items[0]))
      return false;
    *value++ = '\0';
    const size_t length = strlen(value);
    for (unsigned char i = 0; i < count; ++i)
      if (strcmp(items[i].key, item) == 0) // each one is echoed on the serial port, so no repeats
        return false;
    // A longer value would be cut off. Decoding never makes it longer, so it can stay in place.
    if (!webDecode(value, length, value, min(length + 1, max((size_t)151, notifyMaxLength(item) + 1))) || !(original ? setOriginal(item, value, false) : setItem(item, value, false)))
      return false;
    items[count].key = item;
    items[count++].value = value;
  }
  for (int order = 0; order < 3; ++order)
  {
    for (unsigned char i = 0; i < count; ++i)
      if (setOrder(items[i].key) == order)
        original ? setOriginal(items[i].key, items[i].value, true) : setItem(items[i].key, items[i].value, true);
    followUnits();
  }
  settingsChanged = true;
  return count != 0;
}

bool webApiKeyMatches(const char *key)
{
  unsigned char different = settings.apiKey[0] == '\0' || strlen(key) != strlen(settings.apiKey);
  for (unsigned char i = 0; !different && i < 32 && settings.apiKey[i] != '\0'; ++i)
    different |= key[i] ^ settings.apiKey[i];
  return different == 0;
}

// ---------- answers

void webStatus(WebText &out, bool withPid)
{
  out.add("{\"up\":%ld,\"ver\":\"%s\",\"u\":\"%c\",\"max\":%d,\"set\":", (long)uptime, HM_VERSION, pid.getUnits(), safetySetPointMax());
  if (pid.isDisabled())
    out.add("null");
  else
    out.add("%d", pid.isManualOutputMode() ? -pid.getPidOutput() : pid.getSetPoint());
  if (settings.rampStart != 0)
    out.add(",\"ramp\":{\"s\":%d,\"ta\":%d}", settings.rampStart, settings.rampTarget);
  out.add(",\"lid\":%u,\"temps\":[", pid.LidOpenResumeCountdown);
  for (unsigned char i = 0; i < TEMP_COUNT; ++i)
  {
    const TempProbe &p = *pid.Probes[i];
    loadProbeName(i);
    out.add(i ? ",{\"n\":" : "{\"n\":");
    out.addString(editString);
    if (p.hasTemperature())
      out.add(",\"c\":%.1f", p.Temperature);
    else
      out.add(",\"c\":null");
    float rate;
    if (i != 0 && p.hasTemperature() && isTemperature() && risePerHour(i, &rate))
      out.add(",\"dph\":%.1f", rate);
    out.add(",\"a\":{\"l\":%d,\"h\":%d,\"r\":%s}}", p.Alarms.getLow(), p.Alarms.getHigh(),
      p.Alarms.getHighRinging() ? "\"H\"" : p.Alarms.getLowRinging() ? "\"L\"" : "null");
  }
  out.add("],\"fan\":{\"c\":%d,\"a\":%d,\"f\":%d,\"s\":%d}", pid.getPidOutput(), (int)pid.PidOutputAvg,
    pid.getFanPct(), pid.getServoPct());
  char line1[17], line2[17];
  if (safetyText(line1, line2, false))
  {
    for (char *line : { line1, line2 })
      for (char *end = line + strlen(line); end > line && end[-1] == ' '; )
        *--end = '\0';
    out.add(",\"warn\":[");
    out.addString(line1);
    out.add(",");
    out.addString(line2);
    out.add(",%d]", safetyNeedsButton());
  }
  const TempProbe &pit = *pid.Probes[TEMP_CTRL];
  if (withPid)
    out.add(",\"pid\":{\"p\":%.2f,\"i\":%.2f,\"d\":%.2f,\"t\":%.2f}", pid.getPidCurrent(PIDP), pid.getPidCurrent(PIDI),
      pid.getPidCurrent(PIDD), pit.hasTemperature() && pit.hasTemperatureAvg() ? pit.Temperature - pit.TemperatureAvg : 0.0f);
  out.add(",\"tz\":%.1f,\"tzf\":%d}", safetyThermocoupleZero(), zeroFailed);
}

void webConfig(WebText &out)
{
  out.add("{\"u\":\"%c\",\"sp\":\"", settings.units);
  if (pid.isDisabled())
    out.add("O");
  else if (pid.isManualOutputMode())
    out.add("-%d", pid.getPidOutput());
  else if (!isTemperature())
    out.add("0%c", pid.getUnits());
  else
    out.add("%d%c", pid.getSetPoint(), pid.getUnits());
  out.add("\",\"pidp\":%.6g,\"pidi\":%.6g,\"pidd\":%.6g", pid.Pid[PIDP], pid.Pid[PIDI], pid.Pid[PIDD]);
  out.add(",\"fmin\":%d,\"fmax\":%d,\"smin\":%d,\"smax\":%d,\"fsmax\":%d,\"fflor\":%d,\"sceil\":%d", pid.getFanMinSpeed(),
    pid.getFanMaxSpeed(), pid.getServoMinPos(), pid.getServoMaxPos(), pid.getFanMaxStartupSpeed(),
    pid.getFanActiveFloor(), pid.getServoActiveCeil());
  const unsigned char flags = pid.getOutputFlags();
  out.add(",\"oflag0\":%d,\"oflag1\":%d,\"oflag4\":%d,\"oflag5\":%d", flags & 1, flags >> 1 & 1, flags & 0x10, flags & 0x60);
  out.add(",\"lb\":%d,\"lbn\":%d,\"lm_lid_method\":%d,\"lo\":%d,\"ld\":%u", lcd.getBacklight(), Menus.getHomeDisplayMode(),
    settings.lidTrack == 1 ? 2 : pid.LidOpenOffset != 0, pid.LidOpenOffset != 0 ? pid.LidOpenOffset : 6, pid.getLidOpenDuration());
  for (unsigned char i = 0; i < 3; ++i)
    out.add(",\"le%d\":%d,\"lei%d\":%d", i, hmcoreLedConf(i) & 0x7f, i, hmcoreLedConf(i) >> 7);
  out.add(",\"otl\":%d,\"otm\":%d,\"apikey\":", safetyPitLimit(), safetyResponseMinutes());
  out.addString(settings.apiKey);
  for (unsigned char i = 0; i < TEMP_COUNT; ++i)
  {
    const TempProbe &p = *pid.Probes[i];
    loadProbeName(i);
    out.add(",\"pn%d\":", i);
    out.addString(editString);
    out.add(",\"pt%d\":%d,\"po%d\":%d,\"pca%d\":\"%.7e\",\"pcb%d\":\"%.7e\",\"pcc%d\":\"%.7e\",\"pcr%d\":%.6g", i, p.getProbeType(),
      i, p.Offset, i, p.Steinhart[0], i, p.Steinhart[1], i, p.Steinhart[2], i, p.Steinhart[3]);
    for (unsigned char j = 0; j < 2; ++j)
    {
      const unsigned char id = i * 2 + j;
      const char h = j ? 'H' : 'L';
      out.add(",\"pal%c%d\":%d,\"sp%c%d\":", j ? 'h' : 'l', i, p.Alarms.getThreshold(j), h, i);
      out.addString(settings.alarmSet[id]);
      out.add(",\"ra%c%d\":%d", h, i, settings.alarmAction[id]);
    }
  }
  out.add(",\"ramp\":%d,\"ramptrigger\":%d,\"ramptarget\":%d,\"rampwatch\":[", settings.ramp, settings.rampTrigger, settings.rampTarget);
  bool any = false;
  for (unsigned char i = 1; i < TEMP_COUNT; ++i)
    if (settings.rampWatch & bit(i))
    {
      out.add(any ? ",%d" : "%d", i);
      any = true;
    }
  out.add("]");
  notifyConfig(out);
  out.add("}");
}

// ---------- once a second

static void endRamp(void)
{
  settings.ramp = 0;
  settings.rampStart = 0;
  settingsChanged = true;
}

// Lowers the set temperature as the food gets close to done. Follows LinkMeter's ramp.lua.
static void rampDoWork(void)
{
  if (!settings.ramp)
    return;
  const bool running = settings.rampStart != 0;
  // Manual mode, off, or a new set temperature from anywhere else ends it
  if (running && (pid.isDisabled() || pid.isManualOutputMode() || (rampLast != 0 && pid.getSetPoint() != rampLast)))
  {
    endRamp();
    return;
  }
  if (!isTemperature() || pid.isDisabled() || pid.isManualOutputMode())
    return;
  rampLast = running ? pid.getSetPoint() : 0;

  float food = 0;
  unsigned char probes = 0;
  for (unsigned char i = 1; i < TEMP_COUNT; ++i)
    if (settings.rampWatch & bit(i))
    {
      if (!pid.Probes[i]->hasTemperature())
        return; // wait for it
      food += pid.Probes[i]->Temperature;
      ++probes;
    }
  if (probes == 0)
    return;
  food /= probes;

  const int target = settings.rampTarget, trigger = settings.rampTrigger;
  if (!running)
  {
    if (food <= trigger || target <= trigger)
      return;
    settings.rampStart = pid.getSetPoint();
    settingsChanged = true;
    rampWait = 0;
  }
  int next = pid.getSetPoint();
  const bool done = target - food < 1;
  if (done)
    next = target;
  else if (rampWait == 0)
  {
    const float left = min(1.0f, (target - food) / (target - trigger));
    next = (int)ceilf((settings.rampStart - target) * left) + target;
    rampWait = RAMP_SECS;
  }
  --rampWait;
  if (next != pid.getSetPoint())
    adjustSetPoint(next);
  rampLast = pid.getSetPoint();
  if (done)
    endRamp();
}

static void lidTrackDoWork(void)
{
  const TempProbe &pit = *pid.Probes[TEMP_CTRL];
  const LidTrackAdvice a = lidTrack(uptime, pid.isDisabled() || !pit.hasTemperature() || !isTemperature(),
    pid.isManualOutputMode(), pid.getSetPoint(), pit.hasTemperature() ? pit.Temperature : 0, pid.isLidOpen(), isCelsius());
  // It follows the pit all the time, so that it's ready when it's chosen
  if (settings.lidTrack == 1 && a != LID_KEEP)
    groupItem("ld", 2, a == LID_OPENED ? "1" : "0");
}

// What to do when an alarm starts to ring
static void alarmsDoWork(void)
{
  for (unsigned char id = 0; id < ALARM_COUNT; ++id)
  {
    const ProbeAlarm &a = pid.Probes[id / 2]->Alarms;
    const bool ringing = a.Ringing[id % 2];
    const bool started = ringing && !wasRinging[id];
    wasRinging[id] = ringing;
    if (!started)
      continue;
    const int limit = a.getThreshold(id % 2);
    notifyAlarm(id, limit);
    if (settings.alarmSet[id][0] != '\0')
      setSetPoint(settings.alarmSet[id]);
    char value[12];
    snprintf(value, sizeof(value), "%d", settings.alarmAction[id] == ACTION_DISABLE ? -abs(limit) : 0);
    if (settings.alarmAction[id] != ACTION_RING)
      groupItem("al", id, value);
  }
}

void webDoWork(void)
{
  static unsigned long lastSecond;
  static bool started;

  if (!started)
  {
    started = true;
    lastSecond = millis();
  }
  controlLock();
  if (millis() - lastSecond >= 1000)
  {
    lastSecond += 1000;
    ++uptime;
    followUnits();
    if (settings.apiKey[0] == '\0' && wifiIsOn())
    {
      newApiKey();
      settingsChanged = true;
    }
    alarmsDoWork();
    lidTrackDoWork();
    rampDoWork();
    if (uptime % WEB_ROW_SECS == 0)
      logRow();
  }
  // Settings are echoed on the serial port, so wait until they fit
  if (job != NULL && Serial.availableForWrite() > 6144)
  {
    job(jobArg);
    job = NULL;
    xSemaphoreGive(jobDone);
  }
  controlUnlock();

  notifySave();
  // Only this task changes the settings, so the slow part needs no lock
  if (settingsChanged)
  {
    settingsChanged = false;
    prefs.putBytes("settings", &settings, sizeof(settings));
  }
}
