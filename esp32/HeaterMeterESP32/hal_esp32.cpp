// ESP32-S3 hardware layer for HeaterMeter: I2C setup and buttons.
#include <Arduino.h>
#include <Wire.h>
#include <esp_task_wdt.h>
#include "hmcore.h"

#define DEBOUNCE_MS 15

static unsigned char injectedButton;
static unsigned char injectedReads;

void halSetup(void)
{
  pinMode(PIN_BTN_LEFT, INPUT_PULLUP);
  pinMode(PIN_BTN_RIGHT, INPUT_PULLUP);
  pinMode(PIN_BTN_UP, INPUT_PULLUP);
  pinMode(PIN_BTN_DOWN, INPUT_PULLUP);
  Wire.begin(PIN_I2C_SDA, PIN_I2C_SCL);
  Wire.setTimeOut(10);
  Wire1.begin(PIN_LCD_SDA, PIN_LCD_SCL);
  Wire1.setTimeOut(20);
}

static SemaphoreHandle_t controlMutex;

// Before the control task runs there is nothing to share with
void controlLock(void)
{
  if (controlMutex != NULL)
    xSemaphoreTake(controlMutex, portMAX_DELAY);
}

void controlUnlock(void)
{
  if (controlMutex != NULL)
    xSemaphoreGive(controlMutex);
}

static void controlTask(void *)
{
  esp_task_wdt_add(NULL); // restart if this stops for 5 seconds
  TickType_t wake = xTaskGetTickCount();
  for (;;)
  {
    hmcoreControl();
    esp_task_wdt_reset();
    vTaskDelayUntil(&wake, pdMS_TO_TICKS(5));
  }
}

void controlStart(void)
{
  controlMutex = xSemaphoreCreateMutex(); // lends its priority, so the menu can't delay the control
  if (controlMutex == NULL || xTaskCreatePinnedToCore(controlTask, "control", 8192, NULL,
    configMAX_PRIORITIES - 5, NULL, 1) != pdPASS)
    ESP.restart(); // without it nothing runs the blower either
}

static unsigned char readPins(void)
{
  // One button at a time, like the v4.3 resistor ladder
  if (digitalRead(PIN_BTN_LEFT) == LOW) return BUTTON_LEFT;
  if (digitalRead(PIN_BTN_RIGHT) == LOW) return BUTTON_RIGHT;
  if (digitalRead(PIN_BTN_UP) == LOW) return BUTTON_UP;
  if (digitalRead(PIN_BTN_DOWN) == LOW) return BUTTON_DOWN;
  return BUTTON_NONE;
}

static unsigned char stableButton;

// The menu doesn't read the buttons for 250ms after a press, so the debouncing has to
// run by itself. Otherwise a released button still looks pressed at the next read.
void buttonsDoWork(void)
{
  static unsigned char raw;
  static unsigned long rawSince;

  const unsigned char now = readPins();
  if (now != raw)
  {
    raw = now;
    rawSince = millis();
  }
  if (raw != stableButton && millis() - rawSince >= DEBOUNCE_MS)
    stableButton = raw;
}

unsigned char buttonsRead(void)
{
  if (injectedReads != 0)
  {
    --injectedReads;
    return injectedButton;
  }
  return stableButton;
}

void buttonsInject(char key)
{
  injectedReads = 1;
  switch (key)
  {
    case 'l': injectedButton = BUTTON_LEFT; break;
    case 'r': injectedButton = BUTTON_RIGHT; break;
    case 'u': injectedButton = BUTTON_UP; break;
    case 'd': injectedButton = BUTTON_DOWN; break;
    case 'L': injectedButton = BUTTON_LEFT; injectedReads = 6; break;
    default: injectedReads = 0;
  }
}
