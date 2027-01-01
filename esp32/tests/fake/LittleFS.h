#pragma once
#include <sys/stat.h>
#define ARCHIVE_DIR "archive"
struct FakeLittleFS { bool begin(bool) { mkdir(ARCHIVE_DIR, 0700); return true; } }; inline FakeLittleFS LittleFS;
