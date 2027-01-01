// HeaterMeter for the ESP32-S3. Based on HeaterMeter, Copyright 2019 Bryan Mayland,
// MIT License (see LICENSE in the repository root).
//
// Runs the blower and damper of the HeaterMeter ESP32 board. It has only been tested in
// simulation. Don't leave it alone with a fire. See ../README.md.
#include <esp_task_wdt.h>
#include "hmcore.h"
#include "notify.h"
#include "web.h"
#include "wifi_setup.h"

void setup()
{
  hmcoreSetup();
  webSetup();
  webServerSetup();
  controlStart();
  wifiStart();
  webServerStart();
  notifyStart();
  // Busy Wi-Fi may hold up the other core. That must not restart the blower control.
  // (Arduino's disableCore0WDT() leaves a hook behind that fills the serial port with errors.)
  const esp_task_wdt_config_t watchdog = { .timeout_ms = 5000, .idle_core_mask = 0, .trigger_panic = true };
  esp_task_wdt_reconfigure(&watchdog);
  enableLoopWDT(); // restart if the menu stops for 5 seconds
}

void loop()
{
  hmcoreCommands();
  hmcoreUi();
  webDoWork();
  webServerDoWork();
  delay(1);
}
