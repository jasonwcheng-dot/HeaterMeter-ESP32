#pragma once
#include <WiFi.h>
inline int esp_wifi_disconnect() { WiFi.begun = false; return 0; }
