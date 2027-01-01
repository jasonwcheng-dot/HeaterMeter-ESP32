// HeaterMeter Copyright 2019 Bryan Mayland <bmayland@capnbry.net>
#ifndef __HMCORE_H__
#define __HMCORE_H__

#include "hmstrings.h"

#define HEATERMETER_SERIAL 115200 // enable serial interface
//#define HEATERMETER_RFM12  RF12_915MHZ  // enable RFM12B receiving (433MHZ|868MHZ|915MHZ)
#define PIEZO_HZ 4000             // enable piezo buzzer at this frequency

#include "i2clcd.h"
#include "hal_esp32.h"
#include "serialxor.h"
#include "grillpid.h"
#include "hmmenus.h"

// Pins and ADC channels are in hal_esp32.h

void hmcoreSetup(void);
void hmcoreCommands(void);
void hmcoreControl(void);
void hmcoreUi(void);

void eepromLoadConfig(unsigned char forceDefault);
void storePidMode();
void storeSetPoint(int sp);
void loadProbeName(unsigned char probeIndex);
void storeAndReportProbeOffset(unsigned char probeIndex, int offset);
void storeAndReportMaxFanSpeed(unsigned char maxFanSpeed);
void storeLcdBacklight(unsigned char lcdBacklight);
void reportLcdParameters(void);
void Debug_begin(void);
void publishLeds(void);
#define Debug_end Serial_nl
void silenceRingingAlarm(void);

#define LIDPARAM_OFFSET 0
#define LIDPARAM_DURATION 1
#define LIDPARAM_ACTIVE 2
void storeLidParam(unsigned char idx, int val);

// For web.cpp
void hmcoreCommand(char *url);          // without the leading slash, in a buffer of at least 24 bytes
void adjustSetPoint(int sp);            // a small step of the same cook
unsigned char hmcoreLedConf(unsigned char led);

extern GrillPid pid;
extern I2cLcd lcd;

#endif /* __HMCORE_H__ */
