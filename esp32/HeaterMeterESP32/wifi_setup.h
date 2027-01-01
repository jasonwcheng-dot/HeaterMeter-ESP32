// Wi-Fi: joins the saved network, or creates a temporary one for setting it up from a phone.
#ifndef __WIFI_SETUP_H__
#define __WIFI_SETUP_H__

#include <stddef.h>
#include <stdint.h>
#include "web.h"

#define WIFI_HOSTNAME "heatermeter" // http://heatermeter.local

// Starts Wi-Fi in a task of its own
void wifiStart(void);
// One step of that task
void wifiDoWork(void);
// The radio is running
bool wifiIsOn(void);
bool wifiHasStarted(void); // the radio has worked since power-up

// The user is setting up Wi-Fi. The address is that of the temporary network.
bool wifiInSetup(void);
// An IPv4 address, in network byte order, belongs to a phone on the temporary network. Its password
// is only on the HeaterMeter's own screen, so its user is standing there.
bool wifiIsSetupClient(uint32_t address);

enum WifiSecurity { WIFI_OPEN, WIFI_WEP, WIFI_WPA, WIFI_WPA2 };
struct WifiNetwork
{
  uint16_t magic;
  uint8_t mode;     // 0 is none, 1 joins a network, 2 creates one
  uint8_t security;
  uint8_t channel;  // only for creating one
  char ssid[33];
  char pass[65];
};
// Tries it, and keeps it if it works. A network to create is always kept.
void wifiUse(const WifiNetwork &network);

// Starts a scan, or returns the finished one as JSON. False while it's scanning.
bool wifiScan(WebText &out);
// State for the web pages
void wifiReport(WebText &out);

#endif /* __WIFI_SETUP_H__ */
