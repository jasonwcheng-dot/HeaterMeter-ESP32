// LidTrack: sees an open lid in how fast the pit temperature changes, instead of how far it fell.
#ifndef __LIDTRACK_H__
#define __LIDTRACK_H__

#include <stdint.h>

enum LidTrackAdvice { LID_KEEP, LID_OPENED, LID_CLOSED };
// Call once a second. off: no setpoint or no pit temperature.
LidTrackAdvice lidTrack(int32_t now, bool off, bool manual, int setPoint, float pit, bool lidOpen, bool celsius);

#endif /* __LIDTRACK_H__ */
