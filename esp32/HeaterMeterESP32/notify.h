// Alarm messages by email, SMS and push, like LinkMeter's alarm script on the v4.3.
#ifndef __NOTIFY_H__
#define __NOTIFY_H__

#include "web.h"

// The caller holds the control lock for these, except for notifySetup() and notifyStart()
void notifySetup(void);
void notifyStart(void);
// An alarm starts to ring at this limit. Sends the messages that are switched on for it.
void notifyAlarm(unsigned char alarmId, int limit);
// The Test button: as if it rang at the temperature now. False if no message is switched on.
bool notifyTest(unsigned char alarmId);

// Settings, as the web page names them
size_t notifyMaxLength(const char *key); // 0 if it isn't one of these
bool notifySet(const char *key, const char *value, bool apply); // false if the value can't be right
void notifyConfig(WebText &out);
// What happened to the last message of each kind
void notifyReport(WebText &out);

// From loop(), not holding the lock: saves changed settings
void notifySave(void);
// One pass of the sending task, which is the only thing here that waits for the network
void notifyWork(void);

#endif /* __NOTIFY_H__ */
