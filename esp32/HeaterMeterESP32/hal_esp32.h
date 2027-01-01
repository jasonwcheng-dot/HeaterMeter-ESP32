// ESP32-S3 hardware layer for HeaterMeter: pins, probe converter and buttons.
#ifndef __HAL_ESP32_H__
#define __HAL_ESP32_H__

#include <stdint.h>

// ESP32-S3-DevKitC-1 pins. Each button connects its pin to GND.
#define PIN_BTN_LEFT   4
#define PIN_BTN_RIGHT  5
#define PIN_BTN_UP     6
#define PIN_BTN_DOWN   7
#define PIN_I2C_SDA    8  // probe converters
#define PIN_I2C_SCL    9
#define PIN_LCD_SDA    41 // the screen has its own bus, so a fault there can't stop the probes
#define PIN_LCD_SCL    42
#define PIN_BUZZER     40
// Blower, servo and watchdog, used only by outputs.cpp
#define PIN_RAIL_SENSE   1  // 15V supply, divided by 7.2
#define PIN_BLOWER_SENSE 2  // RJ45 pin 5, divided by 4.9
#define PIN_SOCKET_TEMP  10 // thermistor on the thermocouple socket
#define PIN_SERVO        11
#define PIN_BLOWER_VOLTS 12 // PWM, more means a lower voltage
#define PIN_BLOWER_EN    13
#define PIN_HEARTBEAT    14
#define PIN_TACH         15
#define PIN_FAN_PWM      16 // for 4-wire fans, held off in this version
#define PIN_BLOWER_FAULT 17 // low while the electronic fuse reports a fault
#define PIN_SERVO_FAULT  18
#define PIN_SERVO_EN     21

// Channel numbers match the v4.3 analog pins, so serial reports keep their order
#define ADC_FOOD3 2
#define ADC_FOOD2 3
#define ADC_FOOD1 4
#define ADC_PIT   5
#define ADC_CHANNEL_COUNT 6

#define ADS1115_ADDR  0x48 // pit, food 1, food 2, 3.3V supply
#define ADS1115_ADDR2 0x49 // thermocouple, food 3, cable current

// Print the screen text on the serial port whenever it changes
#define MIRROR_LCD_TO_SERIAL 1

void halSetup(void);

// Call often. Keeps the ADS1115 converting without waiting for it.
void adcDoWork(void);
// Measured 3.3V supply, or 0 if the ADS1115 isn't answering
unsigned int analogSupplyMillivolts(void);
// Type K thermocouple, corrected for its socket temperature. False if it can't be trusted.
bool thermocoupleRead(float *celsius);
// Temperature of the thermocouple socket. False if its sensor can't be trusted.
bool socketTemperature(float *celsius);
// Current returning from the damper cable, blower plus servo. False if there's no recent reading.
bool cableCurrent(float *amps);
// Stores the converter's offset. Short the socket with a wire first. False if it isn't shorted.
bool thermocoupleZero(void);

// The control task and the menu share the controller's data. Hold this while using it, never
// while waiting for the screen, flash or anything else that can be slow.
void controlLock(void);
void controlUnlock(void);
// Runs hmcoreControl() every 5ms, ahead of everything else
void controlStart(void);

// Call often. Debounces the buttons.
void buttonsDoWork(void);
// Buttons held now, debounced, as BUTTON_* bits
unsigned char buttonsRead(void);
// Press a button from the serial port: l, r, u, d, or L to hold Left
void buttonsInject(char key);

#endif /* __HAL_ESP32_H__ */
