#pragma once
#include <stdio.h>
#include <string.h>
#include <stdint.h>
#define PROGMEM
#define PSTR(s) (s)
#define pgm_read_byte(p) (*(const uint8_t *)(p))
#define pgm_read_ptr(p) (*(void *const *)(p))
#define memcpy_P memcpy
#define strncmp_P strncmp
#define snprintf_P snprintf
