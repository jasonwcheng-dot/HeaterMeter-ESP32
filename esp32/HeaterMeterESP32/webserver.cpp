// The web server: pages, logins, settings, saved logs and firmware updates.
// Everything here runs in the server's own task, one request at a time.
#include <Arduino.h>
#include <Preferences.h>
#include <LittleFS.h>
#include <WiFi.h>
#include <dirent.h>
#include <unistd.h>
#include <esp_http_server.h>
#include <esp_ota_ops.h>
#include <esp_random.h>
#include <lwip/sockets.h>
#include <mbedtls/pkcs5.h>
#include "hmcore.h"
#include "notify.h"
#include "safety.h"
#include "web.h"
#include "webpages.h"
#include "wifi_setup.h"

#define PASSWORD_MIN     8
#define PASSWORD_ROUNDS  5000
#define SESSIONS         6
#define BODY_MS          5000UL // others can't use the page while this waits
#define WRONG_MAX        5
#define WRONG_WAIT_MS    30000UL
#define ARCHIVE_MAGIC    0x484d4131
#define ARCHIVE_COPY     64   // rows at a time
#define UPDATE_GOOD_SECS 30   // of running before a new version is kept
#define BACKUP_SECS      300  // between copies of the log while there is a pit temperature
#define BACKUP_IDLE_SECS 3600
#define CLOCK_WAIT_SECS  60   // to hear the time before the log's copy is put back

#ifndef ARCHIVE_DIR
#define ARCHIVE_DIR "/littlefs"
#endif

// In every build, so that an update can tell HeaterMeter from other ESP32 programs
static const char UPDATE_MARK[] = "HeaterMeter-ESP32-S3-image";

static httpd_handle_t server;
static Preferences prefs;
static struct { uint8_t salt[16]; uint8_t hash[32]; } password;
static bool havePassword;
static char sessions[SESSIONS][33];
static unsigned char nextSession;
// Wrong passwords for each address, so that one device can't lock out the others
static struct { uint32_t address; unsigned char count; unsigned long at; } wrong[8];
static char body[4096];
static char reply[8192];
static bool storage;

#define BACKUP_PATH ARCHIVE_DIR "/log"
static bool backupUsed; // the copy from before the restart was put back, or isn't wanted

static uint8_t partBuffer[2048];

// ---------- helpers

static esp_err_t send(httpd_req_t *req, const char *status, const char *text, const char *type = "text/plain")
{
  httpd_resp_set_status(req, status);
  httpd_resp_set_type(req, type);
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  httpd_resp_set_hdr(req, "X-Content-Type-Options", "nosniff");
  return httpd_resp_send(req, text, HTTPD_RESP_USE_STRLEN);
}

static esp_err_t sendOk(httpd_req_t *req)
{
  return send(req, "200 OK", "OK");
}

static esp_err_t sendJson(httpd_req_t *req, const WebText &text)
{
  return text.ok ? send(req, "200 OK", text.buf, "application/json") : send(req, "500 Internal Server Error", "Too long");
}

static esp_err_t sendBusy(httpd_req_t *req)
{
  return send(req, "503 Service Unavailable", "The HeaterMeter is busy. Try again");
}

// The value of name in name=value&name=value, decoded. False if it isn't there or doesn't fit.
static bool parameter(const char *text, const char *name, char *out, size_t size)
{
  const size_t n = strlen(name);
  for (const char *p = text; *p; p += strcspn(p, "&"), p += *p == '&')
    if (strncmp(p, name, n) == 0 && p[n] == '=')
    {
      const char *value = p + n + 1;
      char decoded[128];
      if (size > sizeof(decoded) || !webDecode(value, strcspn(value, "&"), decoded, size))
        return false;
      strcpy(out, decoded);
      return true;
    }
  return false;
}

static uint32_t clientAddress(httpd_req_t *req)
{
  struct sockaddr_storage peer = {};
  socklen_t size = sizeof(peer);
  if (getpeername(httpd_req_to_sockfd(req), (struct sockaddr *)&peer, &size) != 0)
    return 0;
  uint32_t address;
  if (peer.ss_family == AF_INET6) // holds an IPv4 address in its last 4 bytes, after ::ffff:
  {
    static const uint8_t IPV4[12] = { 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0xff, 0xff };
    const uint8_t *a = (const uint8_t *)&((const struct sockaddr_in6 *)&peer)->sin6_addr;
    if (memcmp(a, IPV4, sizeof(IPV4)) != 0)
      return 0;
    memcpy(&address, a + sizeof(IPV4), sizeof(address));
  }
  else
    address = ((const struct sockaddr_in *)&peer)->sin_addr.s_addr;
  return address;
}

static bool isSetupClient(httpd_req_t *req)
{
  return wifiIsSetupClient(clientAddress(req));
}

// The browser was sent to the board's number
static bool isNumberPage(httpd_req_t *req)
{
  char host[24];
  return httpd_req_get_hdr_value_str(req, "Host", host, sizeof(host)) == ESP_OK
    && host[0] != '\0' && strspn(host, "0123456789.:") == strlen(host);
}

// The browser was sent to the board's number, or to a name that only exists in a home network.
// Another site could make its own name point here, and its page would then count as ours.
static bool isHomePage(httpd_req_t *req)
{
  static const char *const ENDS[] = { "", ".local", ".lan", ".home", ".home.arpa", ".localdomain", ".internal", ".fritz.box" };
  const size_t n = strlen(WIFI_HOSTNAME);
  char host[40];
  if (isNumberPage(req))
    return true;
  if (httpd_req_get_hdr_value_str(req, "Host", host, sizeof(host)) != ESP_OK || strncasecmp(host, WIFI_HOSTNAME, n) != 0)
    return false;
  host[strcspn(host, ":")] = '\0';
  for (const char *end : ENDS)
    if (strcasecmp(host + n, end) == 0)
      return true;
  return false;
}

static bool sameText(const char *a, const char *b, size_t n)
{
  unsigned char different = 0;
  for (size_t i = 0; i < n; ++i)
    different |= a[i] ^ b[i];
  return different == 0;
}

// The position in sessions, or -1
static int session(httpd_req_t *req)
{
  char cookies[256];
  if (httpd_req_get_hdr_value_str(req, "Cookie", cookies, sizeof(cookies)) != ESP_OK)
    return -1;
  for (const char *p = cookies; *p; p += strcspn(p, ";"), p += strspn(p, "; "))
    if (strncmp(p, "hm=", 3) == 0 && strcspn(p + 3, ";") == 32)
      for (int i = 0; i < SESSIONS; ++i)
        if (sessions[i][0] != '\0' && sameText(p + 3, sessions[i], 32))
          return i;
  return -1;
}

// Until the owner sets a password, everyone in the network may change everything, as on the v4.3
static bool mayChange(httpd_req_t *req)
{
  return havePassword ? session(req) >= 0 : isHomePage(req);
}

// Someone who opened the setup network from the HeaterMeter's own menu, perhaps after losing the password
static bool isOwnerSetup(httpd_req_t *req)
{
  return wifiSetupFromMenu() && isSetupClient(req) && isNumberPage(req);
}

static esp_err_t sendRefused(httpd_req_t *req)
{
  return havePassword ? send(req, "401 Unauthorized", "Log in first")
    : send(req, "403 Forbidden", "Open http://" WIFI_HOSTNAME ".local instead, or set a password there first");
}

// Other web sites can make a browser send a POST, but not with this header
static bool isOwnPage(httpd_req_t *req)
{
  return httpd_req_get_hdr_value_len(req, "X-HeaterMeter") != 0;
}

// Ends a request whose body wasn't read, or the server would wait for the rest of it
static bool dropBody(httpd_req_t *req)
{
  shutdown(httpd_req_to_sockfd(req), SHUT_RD);
  return false;
}

// Call this before refusing a request for another reason, so that the answer arrives
static bool readBody(httpd_req_t *req)
{
  size_t got = 0;
  const unsigned long started = millis();
  body[0] = '\0';
  if (req->content_len >= sizeof(body))
    return dropBody(req);
  while (got < req->content_len)
  {
    const int n = httpd_req_recv(req, body + got, req->content_len - got);
    if (n <= 0)
      return dropBody(req);
    got += n;
    if (got < req->content_len && millis() - started > BODY_MS)
      return dropBody(req);
  }
  body[got] = '\0';
  return strlen(body) == got;
}

// Checks a POST from a web page and reads it. If it's refused, this has answered it.
static bool accept(httpd_req_t *req, bool setupToo = false)
{
  const bool whole = readBody(req);
  if (!isOwnPage(req))
    send(req, "403 Forbidden", "Use the HeaterMeter's own page");
  else if (!mayChange(req) && !(setupToo && isOwnerSetup(req)))
    sendRefused(req);
  else if (!whole)
    send(req, "400 Bad Request", "Not understood");
  else
    return true;
  return false;
}

// ---------- logging in

static void hashPassword(const char *text, uint8_t *hash)
{
  mbedtls_pkcs5_pbkdf2_hmac_ext(MBEDTLS_MD_SHA256, (const unsigned char *)text, strlen(text),
    password.salt, sizeof(password.salt), PASSWORD_ROUNDS, sizeof(password.hash), hash);
}

static void storePassword(const char *text)
{
  esp_fill_random(password.salt, sizeof(password.salt));
  hashPassword(text, password.hash);
  havePassword = prefs.putBytes("password", &password, sizeof(password)) == sizeof(password);
  memset(sessions, 0, sizeof(sessions)); // everyone logs in again
}

static esp_err_t startSession(httpd_req_t *req)
{
  char cookie[80];
  char *token = sessions[nextSession];
  nextSession = (nextSession + 1) % SESSIONS;
  for (unsigned char i = 0; i < 32; ++i)
    token[i] = "0123456789abcdef"[esp_random() & 15];
  token[32] = '\0';
  snprintf(cookie, sizeof(cookie), "hm=%s; Path=/; HttpOnly; SameSite=Strict; Max-Age=2592000", token);
  httpd_resp_set_hdr(req, "Set-Cookie", cookie);
  return sendOk(req);
}

// Where to count wrong passwords from this address
static unsigned char wrongSlot(uint32_t address)
{
  unsigned char slot = 0;
  for (unsigned char i = 0; i < sizeof(wrong) / sizeof(wrong[0]); ++i)
  {
    if (wrong[i].count != 0 && wrong[i].address == address)
      return i;
    if (wrong[slot].count != 0 && (wrong[i].count == 0 || (int32_t)(wrong[i].at - wrong[slot].at) < 0))
      slot = i; // a free one, or the oldest
  }
  wrong[slot].address = address;
  wrong[slot].count = 0;
  return slot;
}

static esp_err_t postLogin(httpd_req_t *req)
{
  char text[65];
  uint8_t hash[32];
  if (!readBody(req) || !isOwnPage(req) || !parameter(body, "password", text, sizeof(text)))
    return send(req, "400 Bad Request", "Not understood");
  if (!havePassword)
    return send(req, "403 Forbidden", "There is no password");
  auto &w = wrong[wrongSlot(clientAddress(req))];
  if (w.count >= WRONG_MAX && millis() - w.at < WRONG_WAIT_MS)
    return send(req, "429 Too Many Requests", "Too many wrong passwords. Wait half a minute");
  hashPassword(text, hash);
  if (!sameText((const char *)hash, (const char *)password.hash, sizeof(hash)))
  {
    w.count = min(w.count + 1, WRONG_MAX);
    w.at = millis();
    return send(req, "401 Unauthorized", "Wrong password");
  }
  w.count = 0;
  return startSession(req);
}

static esp_err_t postLogout(httpd_req_t *req)
{
  const int i = session(req);
  if (readBody(req) && i >= 0 && isOwnPage(req))
    sessions[i][0] = '\0';
  return sendOk(req);
}

static esp_err_t postPassword(httpd_req_t *req)
{
  char text[65];
  if (!accept(req, true))
    return ESP_OK;
  const bool given = parameter(body, "password", text, sizeof(text));
  if (given && text[0] == '\0') // none any more
  {
    if (prefs.isKey("password") && !prefs.remove("password"))
      return send(req, "500 Internal Server Error", "The password could not be removed");
    havePassword = false;
    memset(sessions, 0, sizeof(sessions));
    return sendOk(req);
  }
  if (!given || strlen(text) < PASSWORD_MIN)
    return send(req, "400 Bad Request", "The password needs 8 to 64 characters");
  storePassword(text);
  return startSession(req);
}

// ---------- pages

static esp_err_t sendPage(httpd_req_t *req, const uint8_t *page, size_t size, const char *tag)
{
  char seen[24];
  httpd_resp_set_hdr(req, "Cache-Control", "no-cache");
  httpd_resp_set_hdr(req, "ETag", tag);
  httpd_resp_set_hdr(req, "X-Frame-Options", "DENY");
  httpd_resp_set_hdr(req, "Content-Security-Policy",
    "default-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-ancestors 'none'; form-action 'self'");
  if (httpd_req_get_hdr_value_str(req, "If-None-Match", seen, sizeof(seen)) == ESP_OK && strcmp(seen, tag) == 0)
  {
    httpd_resp_set_status(req, "304 Not Modified");
    return httpd_resp_send(req, NULL, 0);
  }
  httpd_resp_set_type(req, "text/html; charset=utf-8");
  httpd_resp_set_hdr(req, "Content-Encoding", "gzip");
  return httpd_resp_send(req, (const char *)page, size);
}

// A phone that joins the setup network looks for the internet. This answer makes it open the setup page.
static esp_err_t sendToSetup(httpd_req_t *req)
{
  char url[40];
  snprintf(url, sizeof(url), "http://%s/setup", WiFi.softAPIP().toString().c_str());
  httpd_resp_set_hdr(req, "Location", url);
  return send(req, "302 Found", "Opening the setup page");
}

static esp_err_t getHome(httpd_req_t *req)
{
  return isSetupClient(req) && !isNumberPage(req) ? sendToSetup(req) : sendPage(req, PAGE_INDEX, sizeof(PAGE_INDEX), PAGE_INDEX_TAG);
}

static esp_err_t getSetup(httpd_req_t *req)
{
  return sendPage(req, PAGE_SETUP, sizeof(PAGE_SETUP), PAGE_SETUP_TAG);
}

static esp_err_t notFound(httpd_req_t *req, httpd_err_code_t)
{
  return isSetupClient(req) ? sendToSetup(req) : send(req, "404 Not Found", "There is nothing here");
}

// ---------- readings and settings

static esp_err_t getStatus(httpd_req_t *req)
{
  struct Job { WebText out; bool pid; } job = { WebText(reply, sizeof(reply)), strstr(req->uri, "pid=1") != NULL };
  if (!webRun([](void *arg) { Job &j = *(Job *)arg; webStatus(j.out, j.pid); }, &job))
    return sendBusy(req);
  if (job.out.ok)
  {
    --job.out.len; // the closing brace
    job.out.add(",\"admin\":%s,\"wifi\":", mayChange(req) ? "true" : "false");
    // The network's name and address are not for other web sites
    if (isHomePage(req) || session(req) >= 0)
      wifiReport(job.out);
    else
      job.out.add("null");
    job.out.add(",\"pw\":%s,\"log\":%d}", havePassword ? "true" : "false", backupUsed);
  }
  return sendJson(req, job.out);
}

static esp_err_t getConfig(httpd_req_t *req)
{
  if (!mayChange(req))
    return sendRefused(req);
  WebText out(reply, sizeof(reply));
  if (!webRun([](void *arg) { webConfig(*(WebText *)arg); }, &out))
    return sendBusy(req);
  return sendJson(req, out);
}

struct SetJob { char *text; bool original; bool ok; };
static void runSet(void *arg)
{
  SetJob &j = *(SetJob *)arg;
  j.ok = webSet(j.text, j.original);
}

static esp_err_t postSet(httpd_req_t *req)
{
  if (!accept(req))
    return ESP_OK;
  SetJob job = { body, false, false };
  if (!webRun(runSet, &job))
    return sendBusy(req);
  return job.ok ? sendOk(req) : send(req, "400 Bad Request", "Not understood. Nothing was changed");
}

// A link with settings, as on the v4.3. Needs a login or apikey=, also without a password, because any
// web site can make a browser open a link.
static esp_err_t getSet(httpd_req_t *req)
{
  struct Job { SetJob set; char key[40]; bool needKey; bool allowed; } job = {};
  const char *query = strchr(req->uri, '?');
  if (query == NULL || strlen(query + 1) >= sizeof(body))
    return send(req, "400 Bad Request", "Not understood");
  job.needKey = session(req) < 0;
  if (job.needKey && !parameter(query + 1, "apikey", job.key, sizeof(job.key)))
    return send(req, "401 Unauthorized", havePassword ? "Log in to the HeaterMeter's page first, or add apikey="
      : "Add apikey= and the API key from the Configuration page");
  job.set = { strcpy(body, query + 1), true, false };
  if (!webRun([](void *arg) {
      Job &j = *(Job *)arg;
      j.allowed = !j.needKey || webApiKeyMatches(j.key);
      if (j.allowed)
        runSet(&j.set);
    }, &job))
    return sendBusy(req);
  if (!job.allowed)
    return send(req, "401 Unauthorized", "Wrong API key");
  return job.set.ok ? sendOk(req) : send(req, "400 Bad Request", "Not understood. Nothing was changed");
}

// Sends the messages of an alarm as if it rang now
static esp_err_t postAlarmTest(httpd_req_t *req)
{
  struct Job { unsigned int id; bool sent; } job = { TEMP_COUNT * 2, false };
  char id[4];
  if (!accept(req))
    return ESP_OK;
  if (parameter(body, "id", id, sizeof(id)) && isdigit((unsigned char)id[0]))
    job.id = atoi(id);
  if (job.id >= TEMP_COUNT * 2)
    return send(req, "400 Bad Request", "Not understood");
  if (!webRun([](void *arg) { Job &j = *(Job *)arg; j.sent = notifyTest(j.id); }, &job))
    return sendBusy(req);
  return job.sent ? sendOk(req) : send(req, "400 Bad Request", "No message is switched on for this alarm");
}

static esp_err_t getAlerts(httpd_req_t *req)
{
  if (!mayChange(req))
    return sendRefused(req);
  WebText out(reply, sizeof(reply));
  controlLock();
  notifyReport(out);
  controlUnlock();
  return sendJson(req, out);
}

static void backupLog(void *);

static esp_err_t postReboot(httpd_req_t *req)
{
  if (!accept(req))
    return ESP_OK;
  sendOk(req);
  backupLog(NULL);
  delay(500); // for the answer to leave
  webRun([](void *) { char command[24] = "reboot"; hmcoreCommand(command); }, NULL);
  return ESP_OK;
}

// ---------- the temperature log

// Sends rows as they come from next(), which returns false at the end
template <class F> static esp_err_t sendRows(httpd_req_t *req, F next)
{
  bool first = true;
  for (;;)
  {
    WebText out(reply, sizeof(reply));
    WebRow row;
    bool more = true;
    bool celsius;
    int32_t offset;
    for (unsigned char n = 0; n < ARCHIVE_COPY && (more = next(&row, &offset, &celsius)); ++n)
    {
      if (!first)
        out.add(",");
      first = false;
      webRowText(out, row, offset, celsius);
    }
    if (out.len != 0 && httpd_resp_send_chunk(req, out.buf, out.len) != ESP_OK)
      return ESP_FAIL;
    if (!more)
      return ESP_OK;
  }
}

// Copies row number *n, or the oldest one that is left, and steps to the next. False at the end.
static bool copyRow(uint32_t *n, uint32_t end, WebRow *row, bool *celsius)
{
  controlLock();
  if ((int32_t)(*n - webRowFirst()) < 0)
    *n = webRowFirst();
  const bool ok = (int32_t)(end - *n) > 0 && (int32_t)(webRowEnd() - *n) > 0;
  if (ok)
    *row = webRow((*n)++);
  *celsius = pid.getUnits() == 'C';
  controlUnlock();
  return ok;
}

static void logRange(uint32_t *first, uint32_t *end, int32_t *uptime)
{
  controlLock();
  *first = webRowFirst();
  *end = webRowEnd();
  *uptime = webUptime();
  controlUnlock();
}

static esp_err_t getHistory(httpd_req_t *req)
{
  uint32_t n, end;
  int32_t uptime;
  char head[40];
  logRange(&n, &end, &uptime);
  httpd_resp_set_type(req, "application/json");
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  snprintf(head, sizeof(head), "{\"up\":%ld,\"rows\":[", (long)uptime);
  if (httpd_resp_send_chunk(req, head, HTTPD_RESP_USE_STRLEN) != ESP_OK
    || sendRows(req, [&](WebRow *row, int32_t *offset, bool *c) { *offset = 0; return copyRow(&n, end, row, c); }) != ESP_OK
    || httpd_resp_send_chunk(req, "]}", 2) != ESP_OK)
    return ESP_FAIL;
  return httpd_resp_send_chunk(req, NULL, 0);
}

static esp_err_t postHistoryReset(httpd_req_t *req)
{
  if (!accept(req))
    return ESP_OK;
  backupUsed = true;
  remove(BACKUP_PATH);
  controlLock();
  webRowsClear();
  controlUnlock();
  return sendOk(req);
}

// ---------- saved logs: a header and then the rows, in files named 1, 2, 3...

struct ArchiveHeader
{
  uint32_t magic;
  uint32_t count;
  int64_t saved;  // when, in seconds since 1970, from the browser's clock
  int32_t uptime; // the log's clock at that moment
  char name[41];
  char probes[TEMP_COUNT][PROBE_NAME_SIZE + 1];
};

static void archivePath(char *path, size_t size, unsigned int id)
{
  snprintf(path, size, ARCHIVE_DIR "/%u", id);
}

static FILE *openLog(const char *path, const char *mode, ArchiveHeader *h)
{
  FILE *f = storage ? fopen(path, mode) : NULL;
  if (f != NULL && (fread(h, sizeof(*h), 1, f) != 1 || h->magic != ARCHIVE_MAGIC || h->count > WEB_ROWS))
  {
    fclose(f);
    f = NULL;
  }
  if (f != NULL)
    h->name[sizeof(h->name) - 1] = '\0';
  return f;
}

static FILE *openArchive(unsigned int id, const char *mode, ArchiveHeader *h)
{
  char path[64];
  archivePath(path, sizeof(path), id);
  return openLog(path, mode, h);
}

// Calls f for each saved log until it returns false
template <class F> static void eachArchive(F f)
{
  DIR *dir = storage ? opendir(ARCHIVE_DIR) : NULL;
  while (const struct dirent *entry = dir != NULL ? readdir(dir) : NULL)
  {
    const unsigned int id = strtoul(entry->d_name, NULL, 10);
    if (id != 0 && !f(id))
      break;
  }
  if (dir != NULL)
    closedir(dir);
}

static esp_err_t getArchives(httpd_req_t *req)
{
  bool first = true, ok = true;
  httpd_resp_set_type(req, "application/json");
  httpd_resp_set_hdr(req, "Cache-Control", "no-store");
  httpd_resp_send_chunk(req, "[", 1);
  eachArchive([&](unsigned int id) {
    ArchiveHeader h;
    FILE *f = openArchive(id, "rb", &h);
    if (f == NULL)
      return true;
    fclose(f);
    WebText out(reply, sizeof(reply));
    out.add("%s{\"id\":%u,\"name\":", first ? "" : ",", id);
    first = false;
    out.addString(h.name);
    out.add(",\"size\":\"%u KB\",\"time\":%lld000,\"desc\":", (unsigned int)((h.count * sizeof(WebRow) + 1023) / 1024), (long long)h.saved);
    char names[sizeof(h.probes) + 8] = "";
    for (const auto &p : h.probes)
      snprintf(names + strlen(names), sizeof(names) - strlen(names), "%s%.*s", names[0] ? ", " : "", PROBE_NAME_SIZE, p);
    out.addString(names);
    out.add("}");
    ok = out.ok && httpd_resp_send_chunk(req, out.buf, out.len) == ESP_OK;
    return ok;
  });
  if (!ok)
    return ESP_FAIL;
  httpd_resp_send_chunk(req, "]", 1);
  return httpd_resp_send_chunk(req, NULL, 0);
}

static esp_err_t getArchive(httpd_req_t *req)
{
  const char *query = strchr(req->uri, '?');
  char id[12] = "";
  ArchiveHeader h;
  if (query != NULL)
    parameter(query + 1, "id", id, sizeof(id));
  FILE *f = openArchive(strtoul(id, NULL, 10), "rb", &h);
  if (f == NULL)
    return send(req, "404 Not Found", "That log isn't here any more");
  controlLock();
  const bool celsius = pid.getUnits() == 'C';
  controlUnlock();
  httpd_resp_set_type(req, "application/json");
  WebText head(reply, sizeof(reply));
  head.add("{\"up\":%ld,\"saved\":%lld,\"names\":[", (long)h.uptime, (long long)h.saved);
  for (unsigned char i = 0; i < TEMP_COUNT; ++i)
  {
    head.add(i ? "," : "");
    h.probes[i][PROBE_NAME_SIZE] = '\0';
    head.addString(h.probes[i]);
  }
  head.add("],\"rows\":[");
  uint32_t left = h.count;
  const bool ok = httpd_resp_send_chunk(req, head.buf, head.len) == ESP_OK
    && sendRows(req, [&](WebRow *row, int32_t *offset, bool *c) {
      *offset = 0;
      *c = celsius;
      return left != 0 && left-- != 0 && fread(row, sizeof(*row), 1, f) == 1;
    }) == ESP_OK
    && httpd_resp_send_chunk(req, "]}", 2) == ESP_OK;
  fclose(f);
  return ok ? httpd_resp_send_chunk(req, NULL, 0) : ESP_FAIL;
}

// Each piece of flash that is erased holds up everything for about 0.05 seconds, so pause between them
static void flashPause(void)
{
  delay(60);
}

// Writes the log of the cook that is running to a file
static const char *writeLog(const char *path, const char *name, int64_t now)
{
  ArchiveHeader h = {};
  uint32_t n, end;
  if (!storage)
    return "The storage isn't working";
  h.magic = ARCHIVE_MAGIC;
  h.saved = now;
  strcpy(h.name, name);
  if (!webRun([](void *arg) {
      ArchiveHeader &h = *(ArchiveHeader *)arg;
      for (unsigned char i = 0; i < TEMP_COUNT; ++i)
      {
        loadProbeName(i);
        snprintf(h.probes[i], sizeof(h.probes[i]), "%s", editString);
      }
    }, &h))
    return "The HeaterMeter is busy. Try again";
  logRange(&n, &end, &h.uptime);
  if (n == end)
    return "The log is empty";
  FILE *f = fopen(path, "wb+");
  if (f == NULL)
    return "The storage is full. Delete an old log first";
  bool ok = fwrite(&h, sizeof(h), 1, f) == 1;
  WebRow row;
  bool celsius;
  while (ok && copyRow(&n, end, &row, &celsius))
  {
    ok = fwrite(&row, sizeof(row), 1, f) == 1;
    if (++h.count % 200 == 0) // less than one 4KB piece
      flashPause();
  }
  // The count goes in last, so that a power cut can't leave half a log that looks whole
  ok = ok && fseek(f, 0, SEEK_SET) == 0 && fwrite(&h, sizeof(h), 1, f) == 1;
  ok = fclose(f) == 0 && ok;
  if (!ok)
    remove(path);
  return ok ? NULL : "The storage is full. Delete an old log first";
}

static const char *stash(const char *name, int64_t now)
{
  unsigned int id = 1;
  char path[64];
  eachArchive([&](unsigned int used) { id = max(id, used + 1); return true; });
  archivePath(path, sizeof(path), id);
  return writeLog(path, name, now);
}

// ---------- a copy of the log, which brings the graph back after a power cut, like LinkMeter's

static int64_t clockNow(void)
{
  const int64_t now = time(NULL);
  return now > CLOCK_IS_SET ? now : 0;
}

static void backupLog(void *)
{
  static const char NEW_PATH[] = BACKUP_PATH ".new";
  // The old copy stays until the new one is complete
  if (backupUsed && writeLog(NEW_PATH, "", clockNow()) == NULL)
    rename(NEW_PATH, BACKUP_PATH);
}

static void restoreLog(void *)
{
  ArchiveHeader h;
  WebRow row, fresh[8];
  if (backupUsed)
    return;
  backupUsed = true;
  FILE *f = openLog(BACKUP_PATH, "rb", &h);
  if (f == NULL)
    return;
  const int64_t now = clockNow();
  controlLock();
  // The rows since the restart go after the old ones
  const uint32_t count = min(webRowEnd() - webRowFirst(), (uint32_t)(sizeof(fresh) / sizeof(fresh[0])));
  for (uint32_t i = 0; i < count; ++i)
    fresh[i] = webRow(webRowEnd() - count + i);
  webRowsHold(true);
  webRowsClear();
  // Without the time there is no knowing how long the power was off
  const int32_t gap = now != 0 && h.saved != 0 ? constrain(now - h.saved, webUptime(), 86400) : webUptime();
  const int32_t shift = webUptime() - h.uptime - gap;
  const int32_t oldest = webUptime() - 86400;
  controlUnlock();
  while (h.count-- != 0 && fread(&row, sizeof(row), 1, f) == 1)
  {
    row.time += shift;
    if (row.time < oldest)
      continue;
    controlLock();
    webRowAdd(row);
    controlUnlock();
  }
  controlLock();
  for (uint32_t i = 0; i < count; ++i)
    webRowAdd(fresh[i]);
  webRowsHold(false);
  controlUnlock();
  fclose(f);
}

static void backupDoWork(void)
{
  static bool asked;
  static int32_t last;
  const int32_t now = webUptime();
  if (server == NULL)
    return;
  if (!asked && (clockNow() != 0 || now >= CLOCK_WAIT_SECS))
    asked = httpd_queue_work(server, restoreLog, NULL) == ESP_OK;
  if (!asked || now - last < BACKUP_SECS)
    return;
  controlLock();
  const bool pit = pid.Probes[TEMP_CTRL]->hasTemperature();
  controlUnlock();
  if ((pit || now - last >= BACKUP_IDLE_SECS) && httpd_queue_work(server, backupLog, NULL) == ESP_OK)
    last = now;
}

static const char *activate(unsigned int id, int64_t now)
{
  ArchiveHeader h;
  FILE *f = openArchive(id, "rb", &h);
  if (f == NULL)
    return "That log isn't here any more";
  backupUsed = true;
  controlLock();
  webRowsHold(true);
  webRowsClear();
  const int32_t shift = webUptime() - h.uptime - (int32_t)constrain(now - h.saved, 0, 86400);
  const int32_t oldest = webUptime() - 86400;
  controlUnlock();
  WebRow row;
  while (h.count-- != 0 && fread(&row, sizeof(row), 1, f) == 1)
  {
    row.time += shift;
    if (row.time < oldest)
      continue;
    controlLock();
    webRowAdd(row);
    controlUnlock();
  }
  controlLock();
  webRowsHold(false);
  controlUnlock();
  fclose(f);
  return NULL;
}

static const char *renameArchive(unsigned int id, const char *name)
{
  ArchiveHeader h;
  FILE *f = openArchive(id, "rb+", &h);
  if (f == NULL)
    return "That log isn't here any more";
  memset(h.name, 0, sizeof(h.name));
  strcpy(h.name, name);
  const bool ok = fseek(f, 0, SEEK_SET) == 0 && fwrite(&h, sizeof(h), 1, f) == 1;
  return fclose(f) == 0 && ok ? NULL : "The storage is full. Delete an old log first";
}

static esp_err_t postArchive(httpd_req_t *req)
{
  char what[12] = "", name[41] = "", idText[12] = "", nowText[16] = "";
  if (!accept(req))
    return ESP_OK;
  parameter(body, "do", what, sizeof(what));
  parameter(body, "id", idText, sizeof(idText));
  parameter(body, "now", nowText, sizeof(nowText));
  const bool named = parameter(body, "name", name, sizeof(name)) && name[0] != '\0';
  const unsigned int id = strtoul(idText, NULL, 10);
  const char *problem = "Not understood";
  if (strcmp(what, "stash") == 0)
    problem = named ? stash(name, atoll(nowText)) : "The name needs 1 to 40 characters";
  else if (strcmp(what, "rename") == 0)
    problem = named ? renameArchive(id, name) : "The name needs 1 to 40 characters";
  else if (strcmp(what, "activate") == 0)
    problem = activate(id, atoll(nowText));
  else if (strcmp(what, "remove") == 0 && id != 0)
  {
    char path[64];
    archivePath(path, sizeof(path), id);
    problem = storage && remove(path) == 0 ? NULL : "That log isn't here any more";
  }
  return problem == NULL ? sendOk(req) : send(req, "400 Bad Request", problem);
}

// ---------- Wi-Fi

static esp_err_t getScan(httpd_req_t *req)
{
  if (!mayChange(req) && !isOwnerSetup(req))
    return sendRefused(req);
  WebText out(reply, sizeof(reply));
  return wifiScan(out) ? sendJson(req, out) : send(req, "202 Accepted", "");
}

static esp_err_t postWifi(httpd_req_t *req)
{
  char number[4] = "";
  WifiNetwork n = {};
  if (!accept(req, true))
    return ESP_OK;
  parameter(body, "mode", number, sizeof(number));
  n.mode = atoi(number);
  number[0] = '\0';
  parameter(body, "sec", number, sizeof(number));
  n.security = atoi(number);
  number[0] = '\0';
  parameter(body, "ch", number, sizeof(number));
  n.channel = constrain(atoi(number), 1, 13);
  const bool named = parameter(body, "ssid", n.ssid, sizeof(n.ssid)) && n.ssid[0] != '\0';
  parameter(body, "pass", n.pass, sizeof(n.pass));
  const size_t length = strlen(n.pass);
  if (!named || n.mode < 1 || n.mode > 2 || n.security > WIFI_WPA2)
    return send(req, "400 Bad Request", "Not understood");
  if (n.security >= WIFI_WPA && (length < 8 || length > 63))
    return send(req, "400 Bad Request", "The Wi-Fi password needs 8 to 63 characters");
  if (n.mode == 2 && n.security == WIFI_WEP)
    return send(req, "400 Bad Request", "Choose WPA2 to create a network");
  sendOk(req);
  delay(500); // this network may be about to go away
  wifiUse(n);
  return ESP_OK;
}

// ---------- firmware

static esp_err_t updateFailed(httpd_req_t *req, const char *why)
{
  while (!webRun([](void *) { safetyUpdating(false); }, NULL)) // or the blower would stay off
    delay(100);
  httpd_resp_set_hdr(req, "Connection", "close"); // the rest of the file is still coming
  send(req, "400 Bad Request", why);
  return ESP_FAIL;
}

static esp_err_t postUpdate(httpd_req_t *req)
{
  if (!isOwnPage(req) || !mayChange(req))
  {
    sendRefused(req);
    return ESP_FAIL;
  }
  bool idle = false;
  if (!webRun([](void *arg) {
      *(bool *)arg = pid.isDisabled();
      if (pid.isDisabled())
        safetyUpdating(true); // also if someone turns it on meanwhile
    }, &idle))
    return sendBusy(req);
  if (!idle)
  {
    send(req, "409 Conflict", "A cook is running. Turn the setpoint Off first");
    return ESP_FAIL;
  }

  const esp_partition_t *part = esp_ota_get_next_update_partition(NULL);
  esp_ota_handle_t ota;
  if (part == NULL || req->content_len < 100000 || req->content_len > part->size)
    return updateFailed(req, "That isn't a HeaterMeter firmware file");
  if (esp_ota_begin(part, OTA_WITH_SEQUENTIAL_WRITES, &ota) != ESP_OK)
    return updateFailed(req, "The update could not start");

  const size_t markLength = sizeof(UPDATE_MARK) - 1;
  size_t left = req->content_len, kept = 0;
  bool marked = false;
  unsigned char timeouts = 0;
  const char *problem = NULL;
  while (left != 0 && problem == NULL)
  {
    const int n = httpd_req_recv(req, (char *)partBuffer + kept, min(left, sizeof(partBuffer) - kept));
    if (n == HTTPD_SOCK_ERR_TIMEOUT && ++timeouts < 4)
      continue;
    if (n <= 0)
    {
      problem = "The upload was interrupted";
      break;
    }
    timeouts = 0;
    if (left == req->content_len && partBuffer[0] != 0xe9)
      problem = "That isn't a HeaterMeter firmware file";
    else if (esp_ota_write(ota, partBuffer + kept, n) != ESP_OK)
      problem = "Writing the update failed";
    left -= n;
    // Look for the mark, also where it's split between two pieces
    const size_t have = kept + n;
    for (size_t i = 0; !marked && i + markLength <= have; ++i)
      marked = memcmp(partBuffer + i, UPDATE_MARK, markLength) == 0;
    kept = min(have, markLength - 1);
    memmove(partBuffer, partBuffer + have - kept, kept);
  }
  if (problem == NULL && !marked)
    problem = "That isn't a HeaterMeter firmware file";
  if (problem != NULL)
  {
    esp_ota_abort(ota);
    return updateFailed(req, problem);
  }
  if (esp_ota_end(ota) != ESP_OK || esp_ota_set_boot_partition(part) != ESP_OK)
    return updateFailed(req, "The file is damaged. The old version is still in use");
  sendOk(req);
  backupLog(NULL);
  delay(500);
  webRun([](void *) { char command[24] = "reboot"; hmcoreCommand(command); }, NULL);
  return ESP_OK;
}

// A new version has to run for a while before it's kept. If it restarts sooner, the old one returns.
extern "C" bool verifyRollbackLater(void)
{
  return true;
}

static void keepUpdate(void)
{
  static bool done;
  // One without a web page couldn't be replaced from it
  if (done || webUptime() < UPDATE_GOOD_SECS || server == NULL || !wifiHasStarted())
    return;
  done = true;
  esp_ota_img_states_t state;
  if (esp_ota_get_state_partition(esp_ota_get_running_partition(), &state) == ESP_OK && state == ESP_OTA_IMG_PENDING_VERIFY)
    esp_ota_mark_app_valid_cancel_rollback();
}

// ---------- start

void webServerSetup(void)
{
  prefs.begin("login", false);
  havePassword = prefs.getBytesLength("password") == sizeof(password)
    && prefs.getBytes("password", &password, sizeof(password)) == sizeof(password);
  storage = LittleFS.begin(true); // the first time this takes some seconds, so it's before the blower can run
}

void webServerStart(void)
{
  httpd_config_t config = HTTPD_DEFAULT_CONFIG();
  config.core_id = 0; // the blower control has the other one
  config.stack_size = 8192;
  config.max_uri_handlers = 24;
  config.max_open_sockets = 7;
  config.lru_purge_enable = true;
  config.max_uri_len = 512; // the most that the ESP32's library was built for
  config.max_req_hdr_len = 2048;
  if (httpd_start(&server, &config) != ESP_OK)
    return;
  static const struct { const char *uri; httpd_method_t method; esp_err_t (*handler)(httpd_req_t *); } ROUTES[] = {
    { "/", HTTP_GET, getHome }, { "/setup", HTTP_GET, getSetup }, { "/status", HTTP_GET, getStatus },
    { "/config", HTTP_GET, getConfig }, { "/history", HTTP_GET, getHistory }, { "/set", HTTP_GET, getSet },
    { "/archives", HTTP_GET, getArchives }, { "/archive", HTTP_GET, getArchive }, { "/scan", HTTP_GET, getScan },
    { "/login", HTTP_POST, postLogin }, { "/logout", HTTP_POST, postLogout }, { "/password", HTTP_POST, postPassword },
    { "/set", HTTP_POST, postSet }, { "/history/reset", HTTP_POST, postHistoryReset }, { "/archive", HTTP_POST, postArchive },
    { "/wifi", HTTP_POST, postWifi }, { "/update", HTTP_POST, postUpdate }, { "/reboot", HTTP_POST, postReboot },
    { "/alarm/test", HTTP_POST, postAlarmTest }, { "/alerts", HTTP_GET, getAlerts },
  };
  for (const auto &r : ROUTES)
  {
    const httpd_uri_t uri = { r.uri, r.method, r.handler, NULL };
    httpd_register_uri_handler(server, &uri);
  }
  httpd_register_err_handler(server, HTTPD_404_NOT_FOUND, notFound);
}

void webServerDoWork(void)
{
  keepUpdate();
  backupDoWork();
}
