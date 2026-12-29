#ifndef __TONE4KHZ_H__
#define __TONE4KHZ_H__

#define PIN_ALARM 10 // passive piezo buzzer

void tone4khz_init(void);
// Sounds for dur milliseconds. Call tone4khz_doWork() often so it stops on time.
void tone4khz_begin(unsigned char dur);
void tone4khz_doWork(void);
void tone4khz_end(void);

#endif // __TONE4KHZ_H__
