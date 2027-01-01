// HeaterMeter for the ESP32-S3. Based on HeaterMeter, Copyright 2019 Bryan Mayland,
// MIT License (see LICENSE in the repository root).
//
// Runs the blower and damper of the HeaterMeter ESP32 board. It has only been tested in
// simulation. Don't leave it alone with a fire. See ../README.md.
#include "hmcore.h"

void setup()
{
  hmcoreSetup();
  controlStart();
  enableLoopWDT(); // restart if the menu stops for 5 seconds
}

void loop()
{
  hmcoreCommands();
  hmcoreUi();
  delay(1);
}
