// What the Raspberry Pi did on the v4.3: the temperature log, ramp mode, alarm actions, and the
// answers for the web page. webserver.cpp does the HTTP and wifi_setup.cpp the Wi-Fi.
#ifndef __WEB_H__
#define __WEB_H__

#include <stddef.h>
#include <stdint.h>

// Before controlStart()
void webSetup(void);
void webServerSetup(void);
// After it
void webServerStart(void);
// Keeps a firmware update once it has proven itself
void webServerDoWork(void);
// Call often from loop(), not holding the control lock
void webDoWork(void);

// Runs f(arg) in loop(), where the menu and serial commands also run, and waits for it.
// For the web server's task. False if loop() didn't get to it.
bool webRun(void (*f)(void *), void *arg);

// Text being put together in a fixed buffer. ok turns false if it doesn't fit.
struct WebText
{
  char *buf;
  size_t size;
  size_t len;
  bool ok;

  WebText(char *b, size_t n) : buf(b), size(n), len(0), ok(true) { b[0] = '\0'; }
  void add(const char *format, ...) __attribute__((format(printf, 2, 3)));
  void addString(const char *s); // as a JSON string
};

// These run in loop()
void webStatus(WebText &out, bool withPid);
void webConfig(WebText &out);
// Applies settings as key=value&key=value, with %xx codes. original: the grouped format of the
// v4.3, such as fn=10,100. Otherwise one key for each value, as the web page names them.
// False if a setting isn't known, and then nothing has changed.
bool webSet(char *query, bool original);
bool webApiKeyMatches(const char *key);

// Copies length characters, decoding %xx and +. False if the result has a zero in it or needs more than size.
bool webDecode(const char *from, size_t length, char *to, size_t size);

// The temperature log: one row every 30 seconds for 24 hours
struct WebRow
{
  int32_t time;    // seconds since power-up, can be negative for a restored log
  int16_t set;     // 0.1F, or one of the values below
  int16_t temp[4]; // 0.1F
  int8_t out;      // percent, -1 while the lid is open
  int8_t fan;
  int8_t servo;
} __attribute__((packed));
#define ROW_NONE       (-32768) // no reading, or off
#define ROW_MANUAL     (-32767) // manual mode
#define CLOCK_IS_SET   1700000000 // time() is above this once the internet has told the time
#define WEB_ROW_SECS   30
#define WEB_ROWS       2880

// Hold the control lock for these
uint32_t webRowFirst(void);     // rows are numbered from power-up, and old ones go away
uint32_t webRowEnd(void);
const WebRow &webRow(uint32_t number);
void webRowsClear(void);
void webRowsHold(bool hold);     // adds none of its own while an old log is put back
void webRowAdd(const WebRow &row);
int32_t webUptime(void);
// A row's text as the page wants it: [time,set,pit,food 1,2,3,output,fan,servo]
void webRowText(WebText &out, const WebRow &row, int32_t timeOffset, bool celsius);

#endif /* __WEB_H__ */
