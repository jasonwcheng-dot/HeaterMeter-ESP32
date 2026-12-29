// 4kHz alarm tone from the ESP32's PWM hardware, in place of the AVR timer interrupt.
#include <Arduino.h>
#include "tone_4khz.h"

static bool sounding;
static unsigned long startTime;
static unsigned char duration;

void tone4khz_init(void)
{
  ledcAttach(PIN_ALARM, 4000, 8);
  ledcWrite(PIN_ALARM, 0);
}

void tone4khz_begin(unsigned char dur)
{
  startTime = millis();
  duration = dur;
  sounding = true;
  ledcWrite(PIN_ALARM, 128);
}

void tone4khz_end(void)
{
  sounding = false;
  ledcWrite(PIN_ALARM, 0);
}

void tone4khz_doWork(void)
{
  if (sounding && millis() - startTime >= duration)
    tone4khz_end();
}
