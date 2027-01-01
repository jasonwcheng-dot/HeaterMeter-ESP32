// Settings storage. HeaterMeter addresses its settings as 256 bytes of EEPROM, which the
// ESP32 doesn't have. This keeps a copy in memory and saves it to flash.
#ifndef __ECONFIG_H__
#define __ECONFIG_H__

#include <stddef.h>
#include <stdint.h>

void econfig_setup(void);
// Saves changes once they have settled, to limit flash wear
void econfig_doWork(void);
// Have econfig_doWork() save without waiting, for what must survive a power cut
void econfig_urgent(void);
// Saves changes now
void econfig_flush(void);

void econfig_read_block(void *_dst, const void *_src, uint8_t n);
void econfig_write_byte(void *_dst, uint8_t val);
void econfig_write_word(void *_dst, uint16_t val);
void econfig_write_block(const void *_src, void *_dst, uint8_t n);

#endif
