#pragma once
#include <stdio.h>
#include <string>
extern std::string prefsFile; // flash contents, kept between runs
extern int prefsWrites;
class Preferences {
  std::string file(const char *key) { return std::string(key) == "econfig" ? prefsFile : prefsFile + "." + key; }
public:
  bool begin(const char *, bool) { return true; }
  size_t getBytesLength(const char *key) {
    FILE *f = fopen(file(key).c_str(), "rb"); if (!f) return 0;
    fseek(f, 0, SEEK_END); size_t n = ftell(f); fclose(f); return n;
  }
  size_t getBytes(const char *key, void *d, size_t n) { FILE *f = fopen(file(key).c_str(), "rb"); size_t r = fread(d, 1, n, f); fclose(f); return r; }
  size_t putBytes(const char *key, const void *d, size_t n) { ++prefsWrites; FILE *f = fopen(file(key).c_str(), "wb"); if (!f) return 0; size_t r = fwrite(d, 1, n, f); fclose(f); return r; }
};
