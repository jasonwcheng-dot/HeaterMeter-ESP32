#pragma once
#include <stdio.h>
#include <string>
#include <unistd.h>
extern std::string prefsFile; // flash contents, kept between runs
extern int prefsWrites;
class Preferences {
  std::string space; std::string file(const char *key) { return std::string(key) == "econfig" ? prefsFile : prefsFile + "." + space + "." + key; }
public:
  bool begin(const char *s, bool) { space = s; return true; }
  bool isKey(const char *key) { return !access(file(key).c_str(), F_OK); } bool remove(const char *key) { return !unlink(file(key).c_str()); }
  size_t getBytesLength(const char *key) {
    FILE *f = fopen(file(key).c_str(), "rb"); if (!f) return 0;
    fseek(f, 0, SEEK_END); size_t n = ftell(f); fclose(f); return n;
  }
  size_t getBytes(const char *key, void *d, size_t n) { FILE *f = fopen(file(key).c_str(), "rb"); size_t r = fread(d, 1, n, f); fclose(f); return r; }
  size_t putBytes(const char *key, const void *d, size_t n) { ++prefsWrites; FILE *f = fopen(file(key).c_str(), "wb"); if (!f) return 0; size_t r = fwrite(d, 1, n, f); fclose(f); return r; }
};
