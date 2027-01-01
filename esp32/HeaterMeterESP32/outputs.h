// Blower supply, servo and watchdog heartbeat. The only file that drives those pins.
#ifndef __OUTPUTS_H__
#define __OUTPUTS_H__

#include <stdint.h>

// Conditions outputs.cpp has found. safety.cpp turns them into warnings.
#define OUTFAULT_BLOWER    0x01 // electronic fuse or overload, off until the user restarts it
#define OUTFAULT_SERVO     0x02 // the same for the servo
#define OUTFAULT_CABLE     0x04 // voltage on the blower wire while the blower is off
#define OUTFAULT_CHARGER   0x08 // the 15V supply is missing or sags
#define OUTFAULT_NO_BLOWER 0x10 // the blower draws no current
#define OUTFAULT_STALLED   0x20 // a blower that has a speed signal isn't turning
#define OUTFAULT_SENSOR    0x40 // no cable current readings, so the servo stays off

void outputsSetup(void);
// Call every 5ms, from the control loop only. Sends the watchdog heartbeat.
void outputsDoWork(void);
// Both off now, before a restart
void outputsShutdown(void);

// Blower speed from 0 to 100%
void blowerRequest(unsigned char percent);

unsigned char outputsFaults(void);
// The user has asked to try again
void outputsRestart(void);

float outputsBlowerVolts(void); // measured at RJ45 pin 5
float outputsRailVolts(void);   // measured 15V supply
float outputsSetVolts(void);    // what the blower supply is set to, 0 while it's off
float outputsAmps(void);        // blower plus servo
unsigned int outputsBlowerRpm(void);

#endif /* __OUTPUTS_H__ */
