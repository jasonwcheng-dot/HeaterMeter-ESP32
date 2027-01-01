#pragma once
#include <stdint.h>
#include <random>
inline uint32_t esp_random() { static std::random_device d; return d(); }
inline void esp_fill_random(void *p, size_t n) { for (size_t i = 0; i < n; ++i) ((uint8_t *)p)[i] = esp_random(); }
