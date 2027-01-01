// Alarm messages by email, SMS and push. The settings, default texts and $names follow LinkMeter's
// alarm script, copyright Bryan Mayland, MIT License.
#include <Arduino.h>
#include <Preferences.h>
#include <esp_crt_bundle.h>
#include <esp_random.h>
#include <esp_tls.h>
#include <math.h>
#include <time.h>
#include "hmcore.h"
#include "notify.h"
#include "wifi_setup.h"

#define NOTIFY_MAGIC    0x4e31
#define ALARM_COUNT     (TEMP_COUNT * 2)
#define NET_TIMEOUT_MS  15000
#define RETRY_MS        30000UL
#define GIVE_UP_MS      600000UL // an older alarm isn't news any more
#define MAYBE_SENT_MAX  2        // times to send it when the answer got lost, as it may have arrived

enum { EMAIL, SMS, PUSH, CHANNELS };
enum { PUSHBULLET, PUSHOVER };
enum { MAIL_PLAIN, MAIL_STARTTLS, MAIL_TLS };

static struct NotifySettings
{
  uint16_t magic;
  uint8_t on[CHANNELS]; // a bit for each alarm
  uint8_t pushProvider;
  uint8_t mailSecurity;
  uint16_t mailPort;
  char mailHost[65], mailFrom[65], mailUser[65], mailPass[129];
  char emailName[41], emailTo[65], emailSubject[81], emailText[513];
  char smsPhone[21], smsProvider[49], smsOther[49], smsText[161];
  char bulletKey[65], bulletTitle[81];
  char overUser[41], overToken[41], overSound[17];
  char pushText[201];
} settings;

enum { TEXT, LINES, ADDRESS, HOST, PHONE };
static const struct { const char *key; char *value; size_t size; unsigned char kind; } TEXTS[] = {
  { "mhost", settings.mailHost, sizeof(settings.mailHost), HOST },
  { "mfrom", settings.mailFrom, sizeof(settings.mailFrom), ADDRESS },
  { "muser", settings.mailUser, sizeof(settings.mailUser), TEXT },
  { "mpass", settings.mailPass, sizeof(settings.mailPass), TEXT },
  { "etoname", settings.emailName, sizeof(settings.emailName), TEXT },
  { "etoaddress", settings.emailTo, sizeof(settings.emailTo), ADDRESS },
  { "esubject", settings.emailSubject, sizeof(settings.emailSubject), TEXT },
  { "emsg", settings.emailText, sizeof(settings.emailText), LINES },
  { "sphone", settings.smsPhone, sizeof(settings.smsPhone), PHONE },
  { "sprovider", settings.smsProvider, sizeof(settings.smsProvider), HOST },
  { "sother", settings.smsOther, sizeof(settings.smsOther), HOST },
  { "smsg", settings.smsText, sizeof(settings.smsText), TEXT },
  { "pkey", settings.bulletKey, sizeof(settings.bulletKey), TEXT },
  { "ptitle", settings.bulletTitle, sizeof(settings.bulletTitle), TEXT },
  { "puser", settings.overUser, sizeof(settings.overUser), TEXT },
  { "ptoken", settings.overToken, sizeof(settings.overToken), TEXT },
  { "psound", settings.overSound, sizeof(settings.overSound), TEXT },
  { "pmsg", settings.pushText, sizeof(settings.pushText), TEXT },
};
static const char *const CHANNEL_KEYS[CHANNELS] = { "email", "sms", "push" };

// An alarm with everything its messages can mention, because the readings go on changing
struct Event
{
  uint8_t alarm;
  uint8_t waiting; // a bit for each message still to send, 0 when this place is free
  uint8_t maybeSent[CHANNELS];
  bool tried;
  unsigned long since;
  unsigned long lastTry;
  int limit;
  float temp[TEMP_COUNT]; // NAN for none
  char name[TEMP_COUNT][PROBE_NAME_SIZE + 1];
  char set[8];
};

static Preferences prefs;
static bool changed;
static Event events[ALARM_COUNT];
static struct { char text[72]; unsigned char state; int32_t at; } results[CHANNELS];
enum { NOTHING, SENDING, SENT, RETRYING, FAILED };

// ---------- settings

static void setDefaults(void)
{
  memset(&settings, 0, sizeof(settings));
  settings.magic = NOTIFY_MAGIC;
  settings.mailPort = 587;
  settings.mailSecurity = MAIL_STARTTLS;
  settings.pushProvider = PUSHBULLET;
  strcpy(settings.emailSubject, "$pn $al_prep $al_thresh");
  strcpy(settings.emailText, "$pn Alarm ($al_type) $al_prep threshold $al_thresh, currently $pcurr.\n\n"
    "$pn0: $pcurr0\n$pn1: $pcurr1\n$pn2: $pcurr2\n$pn3: $pcurr3\n--\nhttp://$ip/");
  strcpy(settings.smsText, "ALERT $pn is $al_prep $al_thresh ($pcurr)");
  strcpy(settings.bulletTitle, "$pn HM Alert");
  strcpy(settings.overSound, "pushover");
  strcpy(settings.pushText, "$pn $al_type alarm $al_prep $al_thresh, currently $pcurr");
}

void notifySetup(void)
{
  prefs.begin("alert", false);
  if (prefs.getBytesLength("settings") == sizeof(settings))
    prefs.getBytes("settings", &settings, sizeof(settings));
  if (settings.magic != NOTIFY_MAGIC)
    setDefaults();
}

void notifySave(void)
{
  // Only loop() changes the settings, so this needs no lock
  if (!changed)
    return;
  changed = false;
  prefs.putBytes("settings", &settings, sizeof(settings));
}

// The alarm and message kind of a key such as pushH1. False if it isn't one.
static bool isSwitch(const char *key, unsigned char *channel, unsigned char *alarm)
{
  for (unsigned char c = 0; c < CHANNELS; ++c)
  {
    const size_t n = strlen(CHANNEL_KEYS[c]);
    if (strncmp(key, CHANNEL_KEYS[c], n) == 0 && (key[n] == 'L' || key[n] == 'H')
      && key[n + 1] >= '0' && key[n + 1] < '0' + TEMP_COUNT && key[n + 2] == '\0')
    {
      *channel = c;
      *alarm = MAKE_ALARM_ID((key[n + 1] - '0'), (key[n] == 'H'));
      return true;
    }
  }
  return false;
}

size_t notifyMaxLength(const char *key)
{
  unsigned char channel, alarm;
  for (const auto &t : TEXTS)
    if (strcmp(key, t.key) == 0)
      return t.size - 1;
  return isSwitch(key, &channel, &alarm) ? 1 : strcmp(key, "mport") == 0 ? 5 : strcmp(key, "mtls") == 0 ? 1
    : strcmp(key, "pprovider") == 0 ? 10 : 0;
}

// Empty is always fine. Nothing here may end a line, or a message could be made to hold commands.
static bool isValid(const char *s, unsigned char kind)
{
  unsigned char ats = 0;
  for (const char *c = s; *c; ++c)
  {
    const unsigned char u = *c;
    if ((u < ' ' && !(kind == LINES && (u == '\n' || u == '\r' || u == '\t'))) || u == 0x7f)
      return false;
    if (kind == ADDRESS && (u <= ' ' || u > '~' || strchr("<>,;:\"\\()[]", u) != NULL))
      return false;
    if (kind == HOST && !isalnum(u) && u != '.' && u != '-')
      return false;
    if (kind == PHONE && !isdigit(u) && strchr("+-(). ", u) == NULL)
      return false;
    ats += u == '@';
  }
  return kind != ADDRESS || s[0] == '\0' || (ats == 1 && s[0] != '@' && s[strlen(s) - 1] != '@');
}

bool notifySet(const char *key, const char *value, bool apply)
{
  unsigned char channel, alarm;
  const int number = atoi(value);
  if (strlen(value) > notifyMaxLength(key))
    return false;
  for (const auto &t : TEXTS)
    if (strcmp(key, t.key) == 0)
    {
      if (!isValid(value, t.kind))
        return false;
      if (apply)
        strcpy(t.value, value);
      changed |= apply;
      return true;
    }
  if (isSwitch(key, &channel, &alarm))
  {
    if (strcmp(value, "0") != 0 && strcmp(value, "1") != 0)
      return false;
    if (apply)
      settings.on[channel] = (settings.on[channel] & ~bit(alarm)) | (number ? bit(alarm) : 0);
  }
  else if (strcmp(key, "mport") == 0)
  {
    if (number < 1 || number > 65535)
      return false;
    if (apply)
      settings.mailPort = number;
  }
  else if (strcmp(key, "mtls") == 0)
  {
    if (value[0] < '0' || value[0] > '2')
      return false;
    if (apply)
      settings.mailSecurity = number;
  }
  else if (strcmp(key, "pprovider") == 0)
  {
    if (strcmp(value, "pushbullet") != 0 && strcmp(value, "pushover") != 0)
      return false;
    if (apply)
      settings.pushProvider = strcmp(value, "pushover") == 0 ? PUSHOVER : PUSHBULLET;
  }
  else
    return false;
  changed |= apply;
  return true;
}

void notifyConfig(WebText &out)
{
  for (const auto &t : TEXTS)
  {
    out.add(",\"%s\":", t.key);
    // The mail password opens more than this controller, so it never goes back to a browser
    out.addString(t.value == settings.mailPass ? "" : t.value);
  }
  out.add(",\"mpassset\":%d,\"mport\":%u,\"mtls\":%u,\"pprovider\":\"%s\"", settings.mailPass[0] != '\0', settings.mailPort,
    settings.mailSecurity, settings.pushProvider == PUSHOVER ? "pushover" : "pushbullet");
  for (unsigned char c = 0; c < CHANNELS; ++c)
    for (unsigned char i = 0; i < ALARM_COUNT; ++i)
      out.add(",\"%s%c%d\":%d", CHANNEL_KEYS[c], i % 2 ? 'H' : 'L', i / 2, settings.on[c] >> i & 1);
}

void notifyReport(WebText &out)
{
  static const char *const STATES[] = { "", "sending", "sent", "retrying", "failed" };
  out.add("{\"up\":%ld", (long)webUptime());
  for (unsigned char c = 0; c < CHANNELS; ++c)
  {
    out.add(",\"%s\":{\"state\":\"%s\",\"at\":%ld,\"text\":", CHANNEL_KEYS[c], STATES[results[c].state], (long)results[c].at);
    out.addString(results[c].text);
    out.add("}");
  }
  out.add("}");
}

// ---------- new alarms

static void setResult(unsigned char channel, unsigned char state, const char *text)
{
  results[channel].state = state;
  results[channel].at = webUptime();
  snprintf(results[channel].text, sizeof(results[channel].text), "%s", text);
}

static void addEvent(unsigned char alarm, int limit)
{
  uint8_t waiting = 0;
  for (unsigned char c = 0; c < CHANNELS; ++c)
    if (settings.on[c] & bit(alarm))
      waiting |= bit(c);
  if (waiting == 0)
    return;
  Event &e = events[alarm]; // one that is still waiting for the same alarm is old news
  memset(&e, 0, sizeof(e));
  e.alarm = alarm;
  e.limit = limit;
  e.since = millis();
  for (unsigned char i = 0; i < TEMP_COUNT; ++i)
  {
    loadProbeName(i);
    snprintf(e.name[i], sizeof(e.name[i]), "%s", editString);
    e.temp[i] = pid.Probes[i]->hasTemperature() ? pid.Probes[i]->Temperature : NAN;
  }
  if (pid.isDisabled())
    strcpy(e.set, "Off");
  else if (pid.isManualOutputMode())
    strcpy(e.set, "-");
  else
    snprintf(e.set, sizeof(e.set), "%d", pid.getSetPoint());
  e.waiting = waiting;
  for (unsigned char c = 0; c < CHANNELS; ++c)
    if (waiting & bit(c))
      setResult(c, SENDING, "Sending");
}

void notifyAlarm(unsigned char alarmId, int limit)
{
  addEvent(alarmId, abs(limit));
}

bool notifyTest(unsigned char alarmId)
{
  const TempProbe &p = *pid.Probes[ALARM_ID_TO_PROBE(alarmId)];
  if (((settings.on[EMAIL] | settings.on[SMS] | settings.on[PUSH]) & bit(alarmId)) == 0)
    return false;
  addEvent(alarmId, p.hasTemperature() ? (int)p.Temperature : 0);
  return true;
}

// ---------- texts

// Puts the values in place of $name or ${name}. \ before a character keeps it as it is.
static void expand(const Event &e, const char *from, char *to, size_t size)
{
  const unsigned char probe = ALARM_ID_TO_PROBE(e.alarm);
  const bool high = ALARM_ID_TO_IDX(e.alarm) == ALARM_IDX_HIGH;
  size_t n = 0;
  auto put = [&](const char *s) { while (*s && n + 1 < size) to[n++] = *s++; };
  auto putTemp = [&](float t) {
    char text[16] = "";
    if (!isnan(t))
      snprintf(text, sizeof(text), "%.1f", t);
    put(text);
  };
  while (*from)
  {
    char one[2] = { *from++, '\0' };
    if (one[0] == '\\' && *from)
      one[0] = *from++;
    else if (one[0] == '$' && (isalpha((unsigned char)*from) || *from == '{'))
    {
      const bool braces = *from == '{';
      from += braces;
      char name[16] = "";
      size_t length = 0;
      for (; isalnum((unsigned char)*from) || *from == '_'; ++from)
        if (length + 1 < sizeof(name))
          name[length++] = *from;
      if (braces && *from == '}')
        ++from;
      const unsigned char digit = length != 0 ? name[length - 1] - '0' : 255;
      if (strcmp(name, "pn") == 0)
        put(e.name[probe]);
      else if (strcmp(name, "pcurr") == 0)
        putTemp(e.temp[probe]);
      else if (length == 3 && strncmp(name, "pn", 2) == 0 && digit < TEMP_COUNT)
        put(e.name[digit]);
      else if (length == 6 && strncmp(name, "pcurr", 5) == 0 && digit < TEMP_COUNT)
        putTemp(e.temp[digit]);
      else if (strcmp(name, "al_type") == 0)
        put(high ? "H" : "L");
      else if (strcmp(name, "al_prep") == 0)
        put(high ? "above" : "below");
      else if (strcmp(name, "al_thresh") == 0 || strcmp(name, "al_probe") == 0)
      {
        char text[12];
        snprintf(text, sizeof(text), "%d", name[3] == 't' ? e.limit : probe);
        put(text);
      }
      else if (strcmp(name, "sp") == 0)
        put(e.set);
      else if (strcmp(name, "ip") == 0)
      {
        char text[16];
        wifiAddress(text);
        put(text);
      }
      continue;
    }
    put(one);
  }
  to[n] = '\0';
}

static void base64(const char *from, size_t length, char *to, size_t size)
{
  static const char DIGITS[] = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  size_t n = 0;
  for (size_t i = 0; i < length && n + 5 <= size; i += 3)
  {
    const size_t left = length - i;
    const uint32_t v = (uint8_t)from[i] << 16 | (left > 1 ? (uint8_t)from[i + 1] << 8 : 0) | (left > 2 ? (uint8_t)from[i + 2] : 0);
    to[n++] = DIGITS[v >> 18];
    to[n++] = DIGITS[v >> 12 & 63];
    to[n++] = left > 1 ? DIGITS[v >> 6 & 63] : '=';
    to[n++] = left > 2 ? DIGITS[v & 63] : '=';
  }
  to[n] = '\0';
}

static void addEncoded(WebText &out, const char *s)
{
  for (; *s; ++s)
    out.add(isalnum((unsigned char)*s) || strchr("-_.~", *s) != NULL ? "%c" : "%%%02X", (unsigned char)*s);
}

// Text for a mail header. Names in other alphabets need a code there.
static void addHeaderText(WebText &out, const char *s)
{
  bool plain = true;
  for (const char *c = s; *c; ++c)
    plain &= *c >= ' ' && *c <= '~';
  if (plain)
  {
    out.add("%s", s);
    return;
  }
  // At most 75 characters in each piece, and none may cut a character in two
  while (*s)
  {
    size_t n = strlen(s);
    if (n > 42)
      for (n = 42; n > 1 && ((unsigned char)s[n] & 0xc0) == 0x80; )
        --n;
    char coded[64];
    base64(s, n, coded, sizeof(coded));
    out.add("=?UTF-8?B?%s?=%s", coded, s[n] ? "\r\n " : "");
    s += n;
  }
}

// ---------- the connection

struct Link
{
  esp_tls_t *tls;
  const char *host;
  char buffer[256];
  size_t have, used;

  Link() : tls(NULL), host(""), have(0), used(0) {}
  ~Link() { close(); }

  static esp_tls_cfg_t config(bool secure)
  {
    esp_tls_cfg_t c = {};
    c.timeout_ms = NET_TIMEOUT_MS;
    c.is_plain_tcp = !secure;
    c.crt_bundle_attach = esp_crt_bundle_attach; // checks that the server is who it says it is
    return c;
  }

  bool open(const char *h, uint16_t port, bool secure)
  {
    const esp_tls_cfg_t c = config(secure);
    host = h;
    tls = esp_tls_init();
    return tls != NULL && esp_tls_conn_new_sync(host, strlen(host), port, &c, tls) == 1;
  }

  // Starts the encryption on a connection that is already open
  bool secure(void)
  {
    const esp_tls_cfg_t c = config(true);
    have = used = 0; // anything sent before the encryption isn't to be trusted
    return esp_tls_set_conn_state(tls, ESP_TLS_CONNECTING) == ESP_OK
      && esp_tls_conn_new_sync(host, strlen(host), 0, &c, tls) == 1;
  }

  void close(void)
  {
    if (tls != NULL)
      esp_tls_conn_destroy(tls);
    tls = NULL;
  }

  bool write(const char *s, size_t n)
  {
    while (n != 0)
    {
      const ssize_t sent = esp_tls_conn_write(tls, s, n);
      if (sent <= 0)
        return false;
      s += sent;
      n -= sent;
    }
    return true;
  }
  bool write(const char *s) { return write(s, strlen(s)); }

  // A line without its end. A longer one is cut short.
  bool readLine(char *line, size_t size)
  {
    size_t n = 0;
    for (size_t total = 0; total < 4096; ++total)
    {
      if (used == have)
      {
        const ssize_t got = esp_tls_conn_read(tls, buffer, sizeof(buffer));
        if (got <= 0)
          return false;
        have = got;
        used = 0;
      }
      const char c = buffer[used++];
      if (c == '\n')
      {
        line[n] = '\0';
        return true;
      }
      if (c != '\r' && n + 1 < size)
        line[n++] = c;
    }
    return false;
  }
};

// ---------- sending. Only the sending task uses these.

enum Outcome { DONE, REFUSED, TRY_AGAIN, MAYBE }; // MAYBE: the answer got lost
static NotifySettings now; // a copy, so that the settings can change meanwhile
static char why[72];
static char text[1100];
static char request[3600];

static Outcome fail(Outcome outcome, const char *reason, int code = 0)
{
  if (code != 0)
    snprintf(why, sizeof(why), "%s (%d)", reason, code);
  else
    snprintf(why, sizeof(why), "%s", reason);
  return outcome;
}

static Outcome post(const char *host, const char *path, const char *headers, const WebText &content)
{
  Link link;
  char line[160];
  if (!content.ok)
    return fail(REFUSED, "The message is too long");
  if (!link.open(host, 443, true))
    return fail(TRY_AGAIN, "No connection to the push service");
  snprintf(line, sizeof(line), "POST %s HTTP/1.1\r\nHost: %s\r\nConnection: close\r\nContent-Length: %u\r\n", path, host, (unsigned int)content.len);
  if (!link.write(line) || !link.write(headers) || !link.write("\r\n") || !link.write(content.buf, content.len))
    return fail(TRY_AGAIN, "The connection to the push service broke");
  if (!link.readLine(line, sizeof(line)))
    return fail(MAYBE, "No answer from the push service");
  const int code = strncmp(line, "HTTP/1.", 7) == 0 ? atoi(line + 8) : 0;
  if (code == 200)
    return DONE;
  return code >= 400 && code < 500 && code != 429 ? fail(REFUSED, "Refused. Check the keys", code)
    : fail(TRY_AGAIN, "The push service has a problem", code);
}

static Outcome sendPush(const Event &e)
{
  WebText out(request, sizeof(request));
  if (now.pushProvider == PUSHBULLET)
  {
    char headers[160];
    if (now.bulletKey[0] == '\0')
      return fail(REFUSED, "Enter the Pushbullet access token first");
    snprintf(headers, sizeof(headers), "Content-Type: application/json\r\nAccess-Token: %s\r\n", now.bulletKey);
    out.add("{\"type\":\"note\",\"title\":");
    expand(e, now.bulletTitle, text, sizeof(text));
    out.addString(text);
    out.add(",\"body\":");
    expand(e, now.pushText, text, sizeof(text));
    out.addString(text);
    out.add("}");
    return post("api.pushbullet.com", "/v2/pushes", headers, out);
  }
  if (now.overUser[0] == '\0' || now.overToken[0] == '\0')
    return fail(REFUSED, "Enter the Pushover user key and token first");
  expand(e, now.pushText, text, sizeof(text));
  out.add("token=");
  addEncoded(out, now.overToken);
  out.add("&user=");
  addEncoded(out, now.overUser);
  out.add("&sound=");
  addEncoded(out, now.overSound);
  out.add("&message=");
  addEncoded(out, text);
  return post("api.pushover.net", "/1/messages.json", "Content-Type: application/x-www-form-urlencoded\r\n", out);
}

// The code of the mail server's answer, 0 for none. Looks for what it can do after EHLO.
struct Abilities { bool startTls, plain, login; };
static int mailAnswer(Link &link, Abilities *can = NULL)
{
  char line[128];
  do
  {
    if (!link.readLine(line, sizeof(line)) || !isdigit((unsigned char)line[0]) || strlen(line) < 3)
      return 0;
    for (char *c = line; *c; ++c)
      *c = toupper(*c);
    if (can != NULL && strncmp(line + 4, "STARTTLS", 8) == 0)
      can->startTls = true;
    if (can != NULL && strncmp(line + 4, "AUTH", 4) == 0)
    {
      can->plain |= strstr(line, " PLAIN") != NULL;
      can->login |= strstr(line, " LOGIN") != NULL;
    }
  }
  while (line[3] == '-');
  return atoi(line);
}

static int mailCommand(Link &link, const char *a, const char *b = "", const char *c = "", Abilities *can = NULL)
{
  return link.write(a) && link.write(b) && link.write(c) && link.write("\r\n") ? mailAnswer(link, can) : 0;
}

// A problem before the message was handed over. 4xx answers pass, 5xx don't.
static Outcome mailFailed(int code, const char *reason)
{
  return code == 0 ? fail(TRY_AGAIN, "The mail server hung up") : fail(code >= 500 ? REFUSED : TRY_AGAIN, reason, code);
}

static Outcome mailLogin(Link &link, const Abilities &can)
{
  char plain[200], coded[280];
  int code;
  if (can.plain)
  {
    const size_t u = strlen(now.mailUser), p = strlen(now.mailPass);
    plain[0] = '\0';
    memcpy(plain + 1, now.mailUser, u + 1);
    memcpy(plain + 2 + u, now.mailPass, p);
    base64(plain, u + p + 2, coded, sizeof(coded));
    code = mailCommand(link, "AUTH PLAIN ", coded);
  }
  else if (can.login)
  {
    code = mailCommand(link, "AUTH LOGIN");
    if (code == 334)
    {
      base64(now.mailUser, strlen(now.mailUser), coded, sizeof(coded));
      code = mailCommand(link, coded);
    }
    if (code == 334)
    {
      base64(now.mailPass, strlen(now.mailPass), coded, sizeof(coded));
      code = mailCommand(link, coded);
    }
  }
  else
    return fail(REFUSED, "The mail server offers no login that works here");
  return code == 235 ? DONE : mailFailed(code, "The mail server refused the login");
}

// message has its headers, and ends in a line end
static Outcome sendMail(const char *to, const WebText &message)
{
  Link link;
  Abilities can = {};
  const char *const from = now.mailFrom[0] ? now.mailFrom : now.mailUser;
  if (now.mailHost[0] == '\0')
    return fail(REFUSED, "Enter the mail server first");
  if (strchr(from, '@') == NULL || !isValid(from, ADDRESS))
    return fail(REFUSED, "Enter the mail server's From address first");
  if (!message.ok)
    return fail(REFUSED, "The message is too long");
  if (!link.open(now.mailHost, now.mailPort, now.mailSecurity == MAIL_TLS))
    return fail(TRY_AGAIN, "No connection to the mail server");
  int code = mailAnswer(link);
  if (code != 220)
    return mailFailed(code, "The mail server isn't ready");
  code = mailCommand(link, "EHLO " WIFI_HOSTNAME, "", "", &can);
  if (code != 250)
    return mailFailed(code, "The mail server refused to talk");
  if (now.mailSecurity == MAIL_STARTTLS)
  {
    if (!can.startTls)
      return fail(REFUSED, "The mail server doesn't offer STARTTLS");
    code = mailCommand(link, "STARTTLS");
    if (code != 220)
      return mailFailed(code, "The mail server refused encryption");
    if (!link.secure())
      return fail(TRY_AGAIN, "The encryption to the mail server failed");
    can = {};
    code = mailCommand(link, "EHLO " WIFI_HOSTNAME, "", "", &can);
    if (code != 250)
      return mailFailed(code, "The mail server refused to talk");
  }
  if (now.mailUser[0] != '\0')
  {
    const Outcome o = mailLogin(link, can);
    if (o != DONE)
      return o;
  }
  code = mailCommand(link, "MAIL FROM:<", from, ">");
  if (code != 250)
    return mailFailed(code, "The mail server refused the From address");
  code = mailCommand(link, "RCPT TO:<", to, ">");
  if (code != 250 && code != 251)
    return mailFailed(code, "The mail server refused the address");
  code = mailCommand(link, "DATA");
  if (code != 354)
    return mailFailed(code, "The mail server refused the message");
  // Ends each line properly, and doubles a dot that starts one, which would otherwise end the message
  for (const char *p = message.buf; *p; )
  {
    const size_t n = strcspn(p, "\r\n");
    if ((*p == '.' && !link.write(".")) || !link.write(p, n))
      return fail(TRY_AGAIN, "The mail server hung up");
    p += n;
    if (*p == '\0')
      break;
    p += *p == '\r';
    p += *p == '\n';
    if (!link.write("\r\n"))
      return fail(TRY_AGAIN, "The mail server hung up");
  }
  code = mailCommand(link, ".");
  if (code == 0)
    return fail(MAYBE, "No answer from the mail server");
  if (code != 250)
    return mailFailed(code, "The mail server refused the message");
  link.write("QUIT\r\n");
  return DONE;
}

static void addMailHead(WebText &out, const char *name, const char *to)
{
  const time_t t = time(NULL);
  struct tm utc;
  char date[40];
  out.add("From: HeaterMeter <%s>\r\nTo: ", now.mailFrom[0] ? now.mailFrom : now.mailUser);
  if (name[0] != '\0')
  {
    addHeaderText(out, name);
    out.add(" ");
  }
  out.add("<%s>\r\n", to);
  if (t > CLOCK_IS_SET && gmtime_r(&t, &utc) != NULL && strftime(date, sizeof(date), "%a, %d %b %Y %H:%M:%S +0000", &utc) != 0)
    out.add("Date: %s\r\n", date);
  out.add("Message-ID: <%08lx%08lx@" WIFI_HOSTNAME ".local>\r\n", (unsigned long)esp_random(), (unsigned long)esp_random());
  out.add("MIME-Version: 1.0\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: 8bit\r\n");
}

static Outcome sendEmail(const Event &e)
{
  WebText out(request, sizeof(request));
  char name[sizeof(now.emailName)];
  size_t n = 0;
  if (now.emailTo[0] == '\0')
    return fail(REFUSED, "Enter the email address first");
  for (const char *c = now.emailName; *c; ++c)
    if (strchr("<>,;:\"\\()[]@", *c) == NULL) // these mean something in an address
      name[n++] = *c;
  name[n] = '\0';
  addMailHead(out, name, now.emailTo);
  expand(e, now.emailSubject, text, sizeof(text));
  out.add("Subject: ");
  addHeaderText(out, text);
  out.add("\r\n\r\n");
  expand(e, now.emailText, text, sizeof(text));
  out.add("%s\n", text);
  return sendMail(now.emailTo, out);
}

// The phone company turns an email to the number into a text message
static Outcome sendSms(const Event &e)
{
  WebText out(request, sizeof(request));
  const char *const provider = strcmp(now.smsProvider, "other") == 0 ? now.smsOther : now.smsProvider;
  char to[sizeof(now.smsPhone) + sizeof(now.smsOther)];
  size_t n = 0;
  for (const char *c = now.smsPhone; *c; ++c)
    if (isdigit((unsigned char)*c))
      to[n++] = *c;
  if (n == 0 || provider[0] == '\0')
    return fail(REFUSED, "Enter the phone number and provider first");
  snprintf(to + n, sizeof(to) - n, "@%s", provider);
  addMailHead(out, "", to);
  expand(e, now.smsText, text, sizeof(text));
  out.add("\r\n%s\n", text);
  return sendMail(to, out);
}

void notifyWork(void)
{
  static Event e;
  char online[16];
  for (unsigned char i = 0; i < ALARM_COUNT; ++i)
  {
    controlLock();
    Event &stored = events[i];
    const bool due = stored.waiting != 0 && (!stored.tried || millis() - stored.lastTry > RETRY_MS);
    if (due)
    {
      stored.tried = true;
      stored.lastTry = millis();
      e = stored;
      now = settings;
    }
    controlUnlock();
    if (!due)
      continue;
    wifiAddress(online);
    for (unsigned char c = 0; c < CHANNELS; ++c)
    {
      if (!(e.waiting & bit(c)))
        continue;
      Outcome o = online[0] == '\0' ? fail(TRY_AGAIN, "Not connected to Wi-Fi")
        : c == EMAIL ? sendEmail(e) : c == SMS ? sendSms(e) : sendPush(e);
      controlLock();
      // If the same alarm has started again meanwhile, this place holds the new one
      const bool same = stored.since == e.since && stored.limit == e.limit;
      const bool again = (o == TRY_AGAIN || (o == MAYBE && e.maybeSent[c] + 1 < MAYBE_SENT_MAX)) && millis() - e.since < GIVE_UP_MS;
      if (same && o == MAYBE)
        ++stored.maybeSent[c];
      if (same && !again)
        stored.waiting &= ~bit(c);
      if (same)
        setResult(c, o == DONE ? SENT : again ? RETRYING : FAILED, o == DONE ? "Sent" : why);
      controlUnlock();
    }
  }
}

static void notifyTask(void *)
{
  for (;;)
  {
    notifyWork();
    vTaskDelay(pdMS_TO_TICKS(200));
  }
}

void notifyStart(void)
{
  // On the core that the blower control doesn't use, and after the web page
  xTaskCreatePinnedToCore(notifyTask, "notify", 10240, NULL, 1, NULL, 0);
}
