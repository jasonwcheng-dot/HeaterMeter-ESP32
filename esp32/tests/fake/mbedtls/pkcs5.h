// Not a real password hash, only something that depends on every byte
#pragma once
#include <stdint.h>
#include <stddef.h>
#define MBEDTLS_MD_SHA256 0
inline int mbedtls_pkcs5_pbkdf2_hmac_ext(int, const unsigned char *p, size_t pn, const unsigned char *s, size_t sn, unsigned, uint32_t n, unsigned char *out) {
  for (uint32_t k = 0; k < n; ++k) { uint64_t h = 1469598103934665603ull + k; for (size_t i = 0; i < pn + sn; ++i) h = (h ^ (i < pn ? p[i] : s[i - pn])) * 1099511628211ull; out[k] = h >> 32; } return 0;
}
