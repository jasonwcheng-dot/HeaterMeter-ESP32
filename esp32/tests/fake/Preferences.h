#pragma once
#include <stdio.h>
#include <string>
extern std::string prefsFile; // flash contents, kept between runs
extern int prefsWrites;
class Preferences {
public:
  bool begin(const char *, bool) { return true; }
  size_t getBytesLength(const char *) {
    FILE *f = fopen(prefsFile.c_str(), "rb"); if (!f) return 0;
    fseek(f, 0, SEEK_END); size_t n = ftell(f); fclose(f); return n;
  }
  size_t getBytes(const char *, void *d, size_t n) { FILE *f = fopen(prefsFile.c_str(), "rb"); size_t r = fread(d, 1, n, f); fclose(f); return r; }
  size_t putBytes(const char *, const void *d, size_t n) { ++prefsWrites; FILE *f = fopen(prefsFile.c_str(), "wb"); size_t r = fwrite(d, 1, n, f); fclose(f); return r; }
};
