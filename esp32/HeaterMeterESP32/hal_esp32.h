// ESP32-S3 hardware layer for HeaterMeter: pins, probe converter and buttons.
#ifndef __HAL_ESP32_H__
#define __HAL_ESP32_H__

#include <stdint.h>

// ESP32-S3-DevKitC-1 pins. Each button connects its pin to GND.
#define PIN_BTN_LEFT   4
#define PIN_BTN_RIGHT  5
#define PIN_BTN_UP     6
#define PIN_BTN_DOWN   7
#define PIN_I2C_SDA    8
#define PIN_I2C_SCL    9
// The buzzer pin is in tone_4khz.h

// Channel numbers match the v4.3 analog pins, so serial reports keep their order
#define ADC_FOOD3 2
#define ADC_FOOD2 3
#define ADC_FOOD1 4
#define ADC_PIT   5
#define ADC_CHANNEL_COUNT 6

#define ADS1115_ADDR 0x48

// Print the screen text on the serial port whenever it changes
#define MIRROR_LCD_TO_SERIAL 1

void halSetup(void);

// Call often. Keeps the ADS1115 converting without waiting for it.
void adcDoWork(void);
// Measured 3.3V supply, or 0 if the ADS1115 isn't answering
unsigned int analogSupplyMillivolts(void);

// Call often. Debounces the buttons.
void buttonsDoWork(void);
// Buttons held now, debounced, as BUTTON_* bits
unsigned char buttonsRead(void);
// Press a button from the serial port: l, r, u, d, or L to hold Left
void buttonsInject(char key);

#endif /* __HAL_ESP32_H__ */
