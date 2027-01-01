// Decides when the blower must stop, and what to warn about.
#ifndef __SAFETY_H__
#define __SAFETY_H__

#include <stddef.h>
#include <stdint.h>

// In order of importance. The first one present is shown.
enum SafetyFault
{
  FAULT_OVER_TEMP,   // stays until a button is pressed, even through a power cut
  FAULT_CRASHES,     // the same
  FAULT_NO_PROBE,    // ends after 10 seconds of good readings
  FAULT_NO_RESPONSE, // these three stay until a button is pressed
  FAULT_PIT_DROP,
  FAULT_PIT_COOLED,
  FAULT_CABLE,       // from here on, outputs.cpp already stops what it must
  FAULT_BLOWER,
  FAULT_SERVO,
  FAULT_CHARGER,
  FAULT_SENSOR,
  FAULT_NO_BLOWER,
  FAULT_STALLED,
  FAULT_COUNT
};

// Kept through a restart, lost in a power cut
struct SafetyCrashLog
{
  uint32_t magic;
  uint32_t clock;     // seconds of running
  uint32_t crash[3];  // when the last ones happened, newest first, 0 is none
  uint32_t check;
};
extern SafetyCrashLog safetyCrashLog;

// After the settings are loaded
void safetySetup(void);
// Once a second, after the temperatures have been read
void safetyDoWork(void);

// True while the blower must be off and the damper closed
bool safetyBlocksOutput(void);
bool safetyHasFault(SafetyFault fault);
// The user pressed a button while a warning was on: silence it, and try again if that's safe
void safetyButton(void);
// The pit probe has different settings, so it has to prove itself again
void safetyProbeChanged(void);
// The user chose a new temperature or mode
void safetyCookChanged(void);

// A warning should sound and take over the screen
bool safetyIsSounding(void);
// Two lines of 16 characters. False if nothing is wrong.
// With prompt, the second line sometimes says to press a button.
bool safetyText(char *line1, char *line2, bool prompt = true);
// What safetyText() shows is waiting for a button
bool safetyNeedsButton(void);

// Serial commands and reports
void safetyReport(void);
void safetyReportIfChanged(void);
// 0: highest pit temperature, in the current units. 1: minutes at full output without a rise.
void safetyStoreParam(unsigned char idx, int val);

// Updating the firmware: keep the outputs off until the restart
void safetyUpdating(bool on);

int safetyPitLimit(void); // in the current units
int safetyResponseMinutes(void);
// Highest set temperature allowed, in the current units
int safetySetPointMax(void);

float safetyThermocoupleZero(void); // in converter counts
void safetyStoreThermocoupleZero(float counts);

#endif /* __SAFETY_H__ */
