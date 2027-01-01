// A simulated radio with four networks around it, and an address that the web tests can reach.
#pragma once
#include <Arduino.h>
#include <vector>
#include <arpa/inet.h>
struct IPAddress {
  uint32_t a; IPAddress(uint8_t b, uint8_t c, uint8_t d, uint8_t e) : a(b | c << 8 | d << 16 | (uint32_t)e << 24) {} IPAddress(uint32_t v = 0) : a(v) {}
  operator uint32_t() const { return a; }
  std::string toString() const { char s[16]; snprintf(s, sizeof s, "%u.%u.%u.%u", a & 255, a >> 8 & 255, a >> 16 & 255, a >> 24); return s; }
};
enum { WL_DISCONNECTED, WL_CONNECTED, WL_NO_SSID_AVAIL, WL_CONNECT_FAILED };
enum wifi_mode_t { WIFI_OFF, WIFI_STA, WIFI_AP, WIFI_AP_STA };
enum wifi_auth_mode_t { WIFI_AUTH_OPEN, WIFI_AUTH_WEP, WIFI_AUTH_WPA_PSK, WIFI_AUTH_WPA2_PSK, WIFI_AUTH_OWE };
#define WIFI_SCAN_RUNNING (-1)
#define WIFI_SCAN_FAILED (-2)
struct FakeNetwork { std::string ssid, pass; int rssi, channel; wifi_auth_mode_t auth; uint8_t bssid[6]; bool up; };
struct FakeWiFi;
struct FakeSTA { bool connected(); bool hasIP() { return connected(); } };
struct FakeWiFi {
  std::vector<FakeNetwork> around = {{"Backyard", "charcoal1", -48, 6, WIFI_AUTH_WPA2_PSK, {2, 0, 0, 0, 0, 1}, true}, {"Backyard", "charcoal1", -70, 11, WIFI_AUTH_WPA2_PSK, {2, 0, 0, 0, 0, 5}, true},
    {"Joe's \"BBQ\", <b>", "hickory22", -64, 1, WIFI_AUTH_WPA2_PSK, {2, 0, 0, 0, 0, 2}, true}, {"Guest", "", -84, 6, WIFI_AUTH_OPEN, {2, 0, 0, 0, 0, 4}, true}};
  wifi_mode_t m = WIFI_OFF; std::string want, pass, apName, apPass; bool begun = false; unsigned long since = 0, scanAt = 0; bool scanning = false; int apChannel = 0, phones = 0, begins = 0, interruptions = 0; // searching while a phone is on the setup network
  void persistent(bool) {} void setAutoReconnect(bool) {} void setHostname(const char *) {} void setMinSecurity(int) {}
  bool mode(wifi_mode_t x) { m = x; if (!(x & WIFI_AP)) apName = ""; if (!(x & WIFI_STA)) begun = false; return true; }
  void begin(const char *s, const char *p) { if (!(m & WIFI_STA)) { puts("BEGIN WITHOUT STATION MODE"); _Exit(1); } want = s; pass = p ? p : ""; begun = true; since = fakeMillis; ++begins; }
  // Like the real one, this does nothing while it's joining
  bool disconnect(bool = false, bool = false, unsigned long = 0) { if (real() == WL_CONNECTED) begun = false; return true; }
  // Like the real one, this can go on saying connected after the router has ended the connection
  int status() { const int s = real(); if (s == WL_CONNECTED) stale = true; else if (!begun || fakeMillis - since < 2000) stale = false; return stale ? WL_CONNECTED : s; } bool stale = false;
  FakeSTA STA; std::string SSID() { return want; }
  int real() {
    if (!begun || fakeMillis - since < 2000) return WL_DISCONNECTED;
    for (auto &n : around) if (n.up && n.ssid == want) return n.pass == pass ? WL_CONNECTED : WL_DISCONNECTED;
    return WL_NO_SSID_AVAIL;
  }
  IPAddress localIP() { return real() == WL_CONNECTED ? IPAddress(192, 168, 1, 23) : IPAddress(); } IPAddress subnetMask() { return IPAddress(255, 255, 255, 0); }
  // Phones on the setup network come from 127.0.9.x, because that's what a PC can do
  void softAPConfig(IPAddress, IPAddress, IPAddress) {} IPAddress softAPIP() { return IPAddress(127, 0, 9, 1); }
  bool softAP(const char *s, const char *p, int ch = 1) { if (!(m & WIFI_AP)) { puts("NO ACCESS POINT MODE"); _Exit(1); } apName = s; apPass = p ? p : ""; apChannel = ch; return true; }
  void softAPdisconnect(bool) { apName = ""; } int softAPgetStationNum() { return phones; }
  int scanNetworks(bool) { if (begun && real() != WL_CONNECTED) return WIFI_SCAN_FAILED; scanning = true; scanAt = fakeMillis; return WIFI_SCAN_RUNNING; }
  int scanComplete() { if (scanning && fakeMillis - scanAt < 2500) return WIFI_SCAN_RUNNING; scanning = false; return around.size(); } void scanDelete() {}
  std::string SSID(int i) { return around[i].ssid; } int RSSI(int i) { return around[i].rssi; } int channel(int i) { return around[i].channel; } uint8_t *BSSID(int i) { return around[i].bssid; } wifi_auth_mode_t encryptionType(int i) { return around[i].auth; }
};
extern FakeWiFi WiFi; inline bool FakeSTA::connected() { return WiFi.real() == WL_CONNECTED; }
struct FakeNetworkManager { void begin() {} }; extern FakeNetworkManager Network;
