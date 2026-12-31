# HeaterMeter for ESP32

An experimental port of the HeaterMeter v4.3 controller firmware to the ESP32-S3. The aim is one board that does the work of both the Arduino chip and the Raspberry Pi.

> **Don't run a grill with this yet.** This version has no blower or servo output, on purpose. It also lacks the safety features listed under [What's missing](#whats-missing).

The control, probe, alarm and menu code is Bryan Mayland's, from [HeaterMeter](https://github.com/CapnBry/HeaterMeter) (copyright 2019, MIT License). This folder starts from his files in `arduino/heatermeter`, and the git history shows every change made to them.

## What works

- Three thermistor probes (pit, food 1 and food 2) read through an ADS1115 converter
- The v4.3's PID control, lid-open mode, alarms and settings. It calculates the blower and damper positions and shows them, but doesn't drive anything
- The v4.3's four buttons, 16x2 screen and menus
- The v4.3's serial commands and reports
- A preview of the [web page](web/README.md), with a simulated cook. The firmware doesn't serve it yet

## Parts

- ESP32-S3-DevKitC-1 (N8R8)
- ADS1115 converter board
- HeaterMeter-style thermistor probe, plus one 10k 1% resistor for each probe
- Optional: 16x2 screen with an I2C board, four push buttons, passive piezo buzzer

You can start with only the ESP32 board. The screen text appears in the Serial Monitor.

## Wiring

Unplug USB before changing any wiring.

| ESP32-S3 pin | Connects to |
| --- | --- |
| GPIO 4, 5, 6, 7 | Left, Right, Up and Down buttons, each to GND |
| GPIO 8 | SDA on the ADS1115 and the screen |
| GPIO 9 | SCL on the ADS1115 and the screen |
| GPIO 10 | Buzzer, other side to GND |

| ADS1115 pin | Connects to |
| --- | --- |
| VDD | ESP32 **3V3** pin, never 5V |
| GND, ADDR | GND |
| A0 | Pit probe |
| A1 | Food probe 1 |
| A2 | Food probe 2 |
| A3 | ESP32 3V3 pin |

For each probe, put a 10k resistor between its ADS1115 input and 3V3, and connect the probe between that input and GND. Give unused probe inputs the resistor too, or they may show a random temperature.

A3 measures the 3.3V supply, so small changes in it don't affect the readings. That leaves no input for food probe 3, which always shows as unplugged.

**Screen power depends on the screen:**

- **3.3V screen:** connect VCC to 3V3 and GND to GND, with SDA and SCL straight to the ESP32.
- **5V screen:** connect VCC to the 5V pin and GND to GND. Put an I2C level shifter in the SDA and SCL wires. Never connect them straight to the ESP32, because they can carry 5V.

If the screen lights up but shows nothing or solid blocks, turn the small contrast screw on its I2C board.

## Upload

1. In the Arduino IDE, install **esp32 by Espressif Systems**. This version was compiled with 3.3.0.
2. Open `HeaterMeterESP32/HeaterMeterESP32.ino` and choose the board **ESP32S3 Dev Module**.
3. Under Tools, set **USB CDC On Boot: Disabled**, **Flash Size: 8MB** and **PSRAM: OPI PSRAM**.
4. Connect USB to the port marked **UART** and upload.
5. Open the Serial Monitor at **115200** baud, with the line ending set to **New Line**.

Lines starting with `#` show the screen. Lines starting with `$` are HeaterMeter's own reports. Type one of these and press Enter:

| Type | Does |
| --- | --- |
| `l` `r` `u` `d` | Presses Left, Right, Up or Down |
| `L` | Holds Left |
| `/config` | Prints all settings |

## Check the probes

The default probe type is the ThermoWorks Pro-Series, as on the v4.3.

1. Put the probe in stirred ice water. It should read 32°F. Expect up to about 2°F high here, because the converter input draws a little current. By calculation, that error falls below half a degree by 100°F.
2. Put it in boiling water. It should read 212°F at sea level, and about 1.8°F less for each 1,000 feet of altitude.
3. Unplug it. The screen should show "No Pit Probe" within about 2 seconds. A shorted probe or its wiring shows the same message.

## Changes from the v4.3

- **Reset config** happens only if you choose Yes and then press Right. On the v4.3, letting the menu time out on Yes also resets.
- Screen brightness only switches the light on or off, because common I2C boards can't dim.
- Settings are saved to flash about 2 seconds after the last change.
- The serial port runs at 115200 baud instead of 38400, and accepts the one-letter button commands above.
- A probe colder than about -10°F shows as unplugged.
- Impossible settings sent over the serial port are limited or ignored.
- Wireless probes, status LEDs and the raw noise report aren't included.

## What's missing

- Blower and servo output
- Thermocouple pit probes
- Shutdown on over-temperature, restart after a crash, and detection of a stalled blower or a probe that has fallen out
- Stopping the blower in manual mode when the pit probe fails. The v4.3 doesn't do this either
- Wi-Fi, the web page and graphs

## Tests

`tests/run.sh` runs on a PC with bash, g++ and the `timeout` command (missing on a stock Mac), no ESP32 needed.

- It puts the original v4.3 source and this port through the same simulated session of cooks, button presses, alarms, commands and probe readings, then checks that the screen text, serial reports and servo positions are identical. Both are built for a PC, so this doesn't reproduce the v4.3 chip itself. The version line, buzzer and diagnostics page aren't compared.
- It checks the probe, screen, button and settings code against a simulated ADS1115 and screen.

The simulation can't show how real parts behave. **This has not run on a real board yet.**
