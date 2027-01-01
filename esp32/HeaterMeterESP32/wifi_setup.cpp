// Wi-Fi: joins the saved network, or creates a temporary one for setting it up from a phone.
// Runs in its own task on the core that the blower control doesn't use.
#include <Arduino.h>
#include <WiFi.h>
#include <DNSServer.h>
#include <ESPmDNS.h>
#include <Preferences.h>
#include <esp_random.h>
#include <esp_wifi.h>
#include "hmcore.h"
#include "wifi_setup.h"

#define WIFI_MAGIC        0x4849
#define SETUP_SSID        "HeaterMeter"
#define SETUP_PASS_LENGTH 8
#define SETUP_MS          900000UL // the temporary network closes after 15 minutes
#define SETUP_DONE_MS     60000UL  // or a minute after joining, so that the phone can show the address
#define JOIN_MS           25000UL
#define RETRY_MS          30000UL
#define TOAST_MS          25000UL

static const IPAddress SETUP_IP(10, 83, 47, 1);
static const IPAddress SETUP_MASK(255, 255, 255, 0);

static Preferences prefs;
static DNSServer dns;

// Other tasks use these, under the control lock
static WifiNetwork saved;
static WifiNetwork asked;       // by the web page, to try
static bool haveAsked;
static bool wantSetup;          // by the menu
static bool inSetup;
static bool showPassword;       // on the screen now and then, until a phone joins
static char setupPass[SETUP_PASS_LENGTH + 1];
static char address[16];        // on the network, empty if not connected
static char shownSsid[33];
static enum { JOIN_NONE, JOIN_TRYING, JOIN_OK, JOIN_NOT_FOUND, JOIN_FAILED } joinResult;
static bool wantScan;
static bool scanReady;
static struct Found { char ssid[33]; int8_t rssi; uint8_t channel; uint8_t security; uint8_t bssid[6]; } found[24];
static unsigned char foundCount;
static volatile bool on;

// Only the Wi-Fi task uses these
static WifiNetwork trying;
static bool isTrying;
static bool scanning;
static unsigned long setupSince, setupEnds, tryingSince, lastRetry;
static bool mdnsRunning;
static bool radioStarted;
static volatile bool radioWorks;
static unsigned long scannedAt;
static unsigned char scanFailures;

bool wifiIsOn(void)
{
  return on;
}

bool wifiHasStarted(void)
{
  return radioWorks;
}

// WiFi.status() can stay at connected after the router ends the connection
static bool isConnected(void)
{
  return WiFi.STA.connected() && WiFi.STA.hasIP();
}

// WiFi.disconnect() does nothing while it's still joining
static void leave(void)
{
  if (WiFi.STA.connected())
    WiFi.disconnect(false, false, 1000); // wait, or the old connection would look like success
  else
    esp_wifi_disconnect();
}

bool wifiInSetup(void)
{
  return inSetup;
}

static bool sameSubnet(uint32_t a, uint32_t b, uint32_t mask)
{
  return (a & mask) == (b & mask);
}

bool wifiIsSetupClient(uint32_t a)
{
  if (!inSetup || !sameSubnet(a, (uint32_t)WiFi.softAPIP(), (uint32_t)SETUP_MASK))
    return false;
  // If the home network uses the same addresses, there's no telling them apart
  return !isConnected()
    || !sameSubnet(a, (uint32_t)WiFi.localIP(), (uint32_t)WiFi.subnetMask());
}

void wifiUse(const WifiNetwork &network)
{
  controlLock();
  asked = network;
  asked.magic = WIFI_MAGIC;
  haveAsked = true;
  joinResult = JOIN_TRYING;
  controlUnlock();
}

static void store(const WifiNetwork &network)
{
  controlLock();
  saved = network;
  controlUnlock();
  prefs.putBytes("network", &network, sizeof(network));
}

static void setRadio(void)
{
  const bool ap = inSetup || saved.mode == 2;
  const bool sta = inSetup || isTrying || saved.mode == 1;
  if (WiFi.mode(ap && sta ? WIFI_AP_STA : ap ? WIFI_AP : sta ? WIFI_STA : WIFI_OFF))
    radioWorks = true;
  on = ap || sta;
}

static void join(const WifiNetwork &n)
{
  static const wifi_auth_mode_t LOWEST[] = { WIFI_AUTH_OPEN, WIFI_AUTH_WEP, WIFI_AUTH_WPA_PSK, WIFI_AUTH_WPA2_PSK };
  leave();
  WiFi.setMinSecurity(LOWEST[n.security & 3]);
  WiFi.begin(n.ssid, n.security == WIFI_OPEN ? NULL : n.pass);
  lastRetry = millis();
}

static void create(const WifiNetwork &n)
{
  WiFi.softAPConfig(SETUP_IP, SETUP_IP, SETUP_MASK);
  WiFi.softAP(n.ssid, n.security == WIFI_OPEN ? NULL : n.pass, n.channel);
}

// Back to the saved network
static void useSaved(void)
{
  isTrying = false;
  setRadio();
  if (saved.mode == 1)
    join(saved);
  else
    leave();
  if (saved.mode == 2 && !inSetup)
    create(saved);
}

static void startSetup(void)
{
  controlLock();
  inSetup = true;
  controlUnlock();
  setRadio(); // first, because the radio makes the random numbers random
  char pass[sizeof(setupPass)] = "";
  for (unsigned char i = 0; i < SETUP_PASS_LENGTH; ++i)
    pass[i] = "23456789abcdefghjkmnpqrstuvwxyz"[esp_random() % 31]; // none that look alike
  controlLock();
  strcpy(setupPass, pass);
  joinResult = JOIN_NONE;
  controlUnlock();
  // Searching for the saved network would keep interrupting the temporary one
  if (!isConnected())
    leave();
  WiFi.softAPConfig(SETUP_IP, SETUP_IP, SETUP_MASK);
  WiFi.softAP(SETUP_SSID, setupPass);
  dns.start(53, "*", SETUP_IP); // opens the setup page by itself on most phones
  setupSince = millis();
  setupEnds = SETUP_MS;
}

static void endSetup(void)
{
  dns.stop();
  WiFi.softAPdisconnect(false);
  controlLock();
  inSetup = false;
  showPassword = false;
  controlUnlock();
  if (saved.mode == 1 && isConnected())
    setRadio();
  else
    useSaved();
}

static void copyScan(int n)
{
  controlLock();
  foundCount = 0;
  for (int i = 0; i < n && foundCount < sizeof(found) / sizeof(found[0]); ++i)
  {
    Found &f = found[foundCount];
    snprintf(f.ssid, sizeof(f.ssid), "%s", WiFi.SSID(i).c_str());
    if (f.ssid[0] == '\0') // hidden
      continue;
    f.rssi = WiFi.RSSI(i);
    f.channel = WiFi.channel(i);
    memcpy(f.bssid, WiFi.BSSID(i), sizeof(f.bssid));
    switch (WiFi.encryptionType(i))
    {
      case WIFI_AUTH_OPEN: case WIFI_AUTH_OWE: f.security = WIFI_OPEN; break;
      case WIFI_AUTH_WEP: f.security = WIFI_WEP; break;
      case WIFI_AUTH_WPA_PSK: f.security = WIFI_WPA; break;
      default: f.security = WIFI_WPA2;
    }
    ++foundCount;
  }
  scanReady = true;
  scannedAt = millis();
  wantScan = false;
  controlUnlock();
  WiFi.scanDelete();
}

static void scanDoWork(void)
{
  if (scanning)
  {
    const int n = WiFi.scanComplete();
    if (n == WIFI_SCAN_RUNNING)
      return;
    scanning = false;
    copyScan(max(n, 0));
    // The scan interrupted the search for the saved network
    if (!inSetup && !isTrying && saved.mode == 1 && !isConnected())
      join(saved);
  }
  else if (wantScan && !isTrying)
  {
    if (!isConnected())
      leave(); // it can't scan while it's joining
    scanning = WiFi.scanNetworks(true) != WIFI_SCAN_FAILED;
    // It can take a moment to stop joining
    if (scanning || ++scanFailures > 20)
      scanFailures = 0;
    else
      return;
    if (!scanning)
      copyScan(0);
  }
}

static void showAddress(void)
{
  char text[16] = "";
  char ssid[33] = "";
  if (isConnected())
  {
    snprintf(text, sizeof(text), "%s", WiFi.localIP().toString().c_str());
    strcpy(ssid, isTrying ? trying.ssid : saved.ssid);
  }
  else if (!inSetup && saved.mode == 2)
    snprintf(text, sizeof(text), "%s", WiFi.softAPIP().toString().c_str());
  controlLock();
  strcpy(address, text);
  strcpy(shownSsid, ssid[0] ? ssid : saved.ssid);
  controlUnlock();
  if (text[0] != '\0' && !mdnsRunning && MDNS.begin(WIFI_HOSTNAME))
  {
    mdnsRunning = true;
    MDNS.addService("http", "tcp", 80);
  }
}

void wifiDoWork(void)
{
  const unsigned long now = millis();
  if (!radioStarted)
  {
    radioStarted = true;
    WiFi.persistent(false);
    WiFi.setAutoReconnect(false); // done below, so that it never interferes with the setup
    WiFi.setHostname(WIFI_HOSTNAME);
    if (saved.mode != 0)
      useSaved();
    lastRetry = now;
  }

  controlLock();
  const bool startNow = wantSetup;
  const bool tryNow = haveAsked;
  if (tryNow)
    trying = asked;
  wantSetup = haveAsked = false;
  controlUnlock();

  if (startNow)
    startSetup();
  if (tryNow && trying.mode == 2)
  {
    store(trying);
    controlLock();
    joinResult = JOIN_OK;
    controlUnlock();
    if (inSetup) // leave time for the answer
      setupEnds = now - setupSince + 3000;
    else
      useSaved();
  }
  else if (tryNow)
  {
    isTrying = true;
    tryingSince = now;
    setRadio();
    join(trying);
  }

  const bool connected = isConnected();
  if (isTrying && connected && strcmp(WiFi.SSID().c_str(), trying.ssid) == 0)
  {
    store(trying);
    isTrying = false;
    controlLock();
    joinResult = JOIN_OK;
    showPassword = false;
    controlUnlock();
    if (inSetup)
      setupEnds = now - setupSince + SETUP_DONE_MS;
    else
      setRadio();
  }
  else if (isTrying && now - tryingSince > JOIN_MS)
  {
    controlLock();
    joinResult = WiFi.status() == WL_NO_SSID_AVAIL ? JOIN_NOT_FOUND : JOIN_FAILED;
    controlUnlock();
    isTrying = false;
    leave();
    if (!inSetup)
      useSaved();
  }
  else if (isTrying && !connected && now - lastRetry > JOIN_MS / 3)
    join(trying);
  else if (!isTrying && !inSetup && !scanning && saved.mode == 1 && !connected && now - lastRetry > RETRY_MS)
    join(saved);

  if (inSetup && now - setupSince > setupEnds && !isTrying)
    endSetup();
  else if (inSetup && showPassword && WiFi.softAPgetStationNum() != 0)
  {
    controlLock();
    showPassword = false;
    controlUnlock();
  }
  scanDoWork();
  showAddress();
}

static void wifiTask(void *)
{
  for (;;)
  {
    wifiDoWork();
    vTaskDelay(pdMS_TO_TICKS(100));
  }
}

// ---------- the Network screen of the menu, and the temporary network's password

// The screen shows plain characters only, and a comma ends the line
static void addLine(char *msg, const char *text)
{
  size_t n = strlen(msg);
  msg[n++] = ',';
  for (unsigned char i = 0; i < 16 && text[i]; ++i)
    msg[n++] = text[i] < ' ' || text[i] > '~' ? '?' : text[i] == ',' ? '.' : text[i];
  msg[n] = '\0';
}

static void passwordLines(char *msg)
{
  char line[17];
  snprintf(line, sizeof(line), "Pass: %s", setupPass);
  addLine(msg, "Join " SETUP_SSID);
  addLine(msg, line);
}

// Runs under the control lock
static void networkMenu(int screen, button_t button, char *msg)
{
  if (screen == 1 && button == BUTTON_UP)
  {
    wantSetup = showPassword = true;
    screen = 2;
  }
  else if (button == BUTTON_UP || button == BUTTON_DOWN)
    screen = screen == 1 || inSetup ? 0 : 1;
  sprintf(msg, "%d", screen);
  if (screen == 1)
  {
    addLine(msg, "Set up Wi-Fi?");
    addLine(msg, "Up: yes Down: no");
  }
  else if (screen == 2)
  {
    addLine(msg, "Starting setup");
    addLine(msg, "Please wait");
  }
  else if (inSetup && address[0] == '\0' && setupPass[0] != '\0')
    passwordLines(msg);
  else if (saved.mode == 0 && address[0] == '\0')
  {
    addLine(msg, "Wi-Fi is not set");
    addLine(msg, "Press Up");
  }
  else
  {
    addLine(msg, shownSsid);
    addLine(msg, address[0] ? address : "Not connected");
  }
}

// Puts the password on the home screen now and then. From loop(), under the control lock.
static void wifiScreenDoWork(void)
{
  static unsigned long last;
  const state_t state = Menus.getState();
  if (!showPassword || !inSetup || setupPass[0] == '\0' || millis() - last < TOAST_MS
    || (state != ST_NETINFO && (state < ST_HOME_FOOD1 || state > ST_HOME_NOPROBES)))
    return;
  last = millis();
  char msg[48] = "";
  passwordLines(msg);
  Menus.displayToast(msg + 1);
}

void wifiStart(void)
{
  prefs.begin("wifi", false);
  if (prefs.getBytesLength("network") == sizeof(saved))
    prefs.getBytes("network", &saved, sizeof(saved));
  if (saved.magic != WIFI_MAGIC || saved.mode > 2)
    memset(&saved, 0, sizeof(saved));
  saved.ssid[32] = saved.pass[64] = '\0';
  strcpy(shownSsid, saved.ssid);
  if (saved.mode == 0)
    wantSetup = showPassword = true; // a new board
  Menus.setHostStateOnline();
  Menus.setHostMenu(networkMenu);
  webOnLoop(wifiScreenDoWork);
  Network.begin(); // here, because two tasks starting it at once would crash
  xTaskCreatePinnedToCore(wifiTask, "wifi", 6144, NULL, 3, NULL, 0);
}

// ---------- for the web pages

bool wifiScan(WebText &out)
{
  controlLock();
  const bool ready = scanReady && millis() - scannedAt < 30000; // or someone asked long ago
  if (!ready)
    wantScan = true;
  scanReady = false;
  if (ready)
  {
    static const char *const SECURITY[] = { "Open", "WEP", "WPA", "WPA2" };
    out.add("[");
    for (unsigned char i = 0; i < foundCount; ++i)
    {
      const Found &f = found[i];
      out.add(i ? ",{\"ssid\":" : "{\"ssid\":");
      out.addString(f.ssid);
      out.add(",\"q\":%d,\"db\":%d,\"bssid\":\"%02X:%02X:%02X:%02X:%02X:%02X\",\"sec\":\"%s\",\"ch\":%d}",
        constrain(2 * (f.rssi + 100), 0, 100), f.rssi, f.bssid[0], f.bssid[1], f.bssid[2], f.bssid[3], f.bssid[4],
        f.bssid[5], SECURITY[f.security], f.channel);
    }
    out.add("]");
  }
  controlUnlock();
  return ready;
}

void wifiReport(WebText &out)
{
  static const char *const RESULT[] = { "", "trying", "ok", "notfound", "failed" };
  controlLock();
  out.add("{\"mode\":%d,\"ssid\":", saved.mode);
  out.addString(shownSsid);
  out.add(",\"ip\":\"%s\",\"join\":\"%s\",\"setup\":%s}", address, RESULT[joinResult], inSetup ? "true" : "false");
  controlUnlock();
}
