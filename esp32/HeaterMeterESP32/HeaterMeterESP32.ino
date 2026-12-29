// HeaterMeter for the ESP32-S3. Based on HeaterMeter, Copyright 2019 Bryan Mayland,
// MIT License (see LICENSE in the repository root).
//
// This version reads real probes and runs the control calculations and menus. It has
// NO blower or servo output and must not be used to run a grill. See ../README.md.
#include "hmcore.h"

void setup()
{
  hmcoreSetup();
}

void loop()
{
  hmcoreLoop();
  delay(1);
}
