# HeaterMeter for ESP32

An experimental port of the HeaterMeter v4.3 controller firmware to the ESP32-S3. The aim is one board that does the work of both the Arduino chip and the Raspberry Pi.

> **Never leave a fire alone with this yet.** It drives the blower and damper, has safety stops and serves a web page, but all of it has only been tested in simulation. Nothing here has run on a real board.

The control, probe, alarm and menu code is Bryan Mayland's, from [HeaterMeter](https://github.com/CapnBry/HeaterMeter) (copyright 2019, MIT License). This folder starts from his files in `arduino/heatermeter`, and the git history shows every change made to them.

## What works

- Pit probe: a thermistor or a type K thermocouple. Three thermistor food probes
- Blower speed by voltage, 5V to 11.2V, for any 12V HeaterMeter blower
- Servo damper, with the v4.3's end positions and slow movement
- [Safety stops and warnings](SAFETY.md)
- The v4.3's PID control, both ways to detect an open lid, alarms and settings
- The v4.3's alarm messages by email, SMS and push (Pushbullet or Pushover)
- The v4.3's four buttons, 16x2 screen and menus
- The v4.3's serial commands and reports
- The [web page](web/README.md), served by the ESP32 itself: live temperatures, a 24-hour graph, every setting, alarms that change the setpoint, ramp mode and saved cooks. No Raspberry Pi and no cloud account. The graph comes back after a power cut
- Wi-Fi setup from a phone
- Firmware updates from the web page

## Hardware

The firmware is written for the [HeaterMeter ESP32 board](hardware/README.md). Its pins are in `HeaterMeterESP32/hal_esp32.h`.

You can also start with a bare ESP32-S3-DevKitC-1. The screen text appears in the Serial Monitor, and the buttons work from there too. Without the rest of the board it shows "No Pit Probe" and a charger warning, and keeps both outputs off.

**Don't build the blower and servo circuit on a breadboard.** The firmware relies on the board's fuses, watchdog and current measurement.

## Upload

1. In the Arduino IDE, install **esp32 by Espressif Systems**. This version was compiled with 3.3.0.
2. Open `HeaterMeterESP32/HeaterMeterESP32.ino` and choose the board **ESP32S3 Dev Module**.
3. Under Tools, set **USB CDC On Boot: Disabled**, **Flash Size: 8MB**, **Partition Scheme: 8M with spiffs (3MB APP/1.5MB SPIFFS)** and **PSRAM: OPI PSRAM**. The partition scheme can't be changed later from the web page.
4. Connect USB to the port marked **UART** and upload.
5. Open the Serial Monitor at **115200** baud, with the line ending set to **New Line**.

Lines starting with `#` show the screen. Lines starting with `$` are HeaterMeter's own reports. Type one of these and press Enter:

| Type | Does |
| --- | --- |
| `l` `r` `u` `d` | Presses Left, Right, Up or Down |
| `L` | Holds Left |
| `/config` | Prints all settings |
| `/set?sp=-50` | Manual mode at 50%. Use `/set?sp=225F` to go back |
| `/set?pc0,,,,,3` | Thermocouple as the pit probe. `1` is a thermistor |
| `/set?tz=1` | Stores the thermocouple's zero (see below) |
| `/set?ot=550,20` | Highest pit temperature, then minutes at full output without a rise |
| `/set?sf=1` | Answers a warning, like pressing a button |

Every 4 seconds `HMOU` reports the blower setting, the measured blower voltage, the cable current, the 15V supply and the blower's rpm. `HMSF` reports a warning when it starts or ends.

## Connect it to Wi-Fi

1. A new board creates a network called **heatermeter**, without a password, as the original did.
2. Join that network with a phone. The setup page opens by itself. If it doesn't, open http://10.83.47.1/setup.
3. Choose your home network and type its password. If there is no Wi-Fi where you cook, stay on the HeaterMeter's network and use the link to the normal page.
4. Put the phone back on your home network and open **http://heatermeter.local**. If that doesn't work, use the address on the setup page or on the screen's Network page.

The setup network closes a minute after the HeaterMeter has joined yours. Until then it stays open to anyone nearby. To open it again for 15 minutes, go to the Network page on the screen, press Up, and press Up again.

**Set a password.** As on the original, there is none at first, so anyone on your network can change the setpoint, the settings and the firmware. Choose one on the Configuration tab under HeaterMeter Information. If you forget it, open the setup network from the screen, join it and choose **Remove it** on the setup page.

- With a password, anyone on your network can still see the temperatures, but changing anything needs the password.
- Without one, the page only takes changes at http://heatermeter.local (or `.lan`, `.home` and similar) or at its number. This keeps other web sites that you visit from reaching it.
- The page uses plain HTTP, so someone who can read your Wi-Fi traffic could read the password. Don't use one that you use elsewhere, and don't open the HeaterMeter to the internet.
- The passwords for your Wi-Fi and mail account, and the push keys, are stored unencrypted in the ESP32. Erase the flash before you give the board away.
- The graph is copied to flash every 5 minutes, so a power cut loses the last few minutes. Save a cook on the Archive tab to keep it for longer than 24 hours.
- The page can't restart the blower after a safety stop that needs a button. Someone has to press a button on the HeaterMeter.
- Updates are refused during a cook. If a new version doesn't keep running with its Wi-Fi for 30 seconds, the next restart brings the old one back.

## Get alarm messages

On the Alarms tab, switch on Email, SMS or Push beside an alarm, fill in the section for it, and press **Save & Apply**. **Test** sends the messages with the temperature now.

- **Push** is the simplest. Enter a Pushbullet access token, or a Pushover user key and application token.
- **Email** needs the Mail Server section, with your own mail account. Gmail, Yahoo and iCloud want an app password instead of your normal one.
- **SMS** is an email to your phone company, which turns it into a text message. Companies are ending this. AT&T has [stopped](https://www.att.com/StopEmail2Text), and Verizon says it [will](https://www.verizon.com/support/vtext-vzwpix-shutdown/).

A message that can't be sent is tried again every 30 seconds for 10 minutes. The Alarms tab shows what happened to the last one.

## Check the probes

The default probe type is the ThermoWorks Pro-Series, as on the v4.3.

1. Put the probe in stirred ice water. It should read 32°F. Expect up to about 2°F high here, because the converter input draws a little current. By calculation, that error falls below half a degree by 100°F.
2. Put it in boiling water. It should read 212°F at sea level, and about 1.8°F less for each 1,000 feet of altitude.
3. Unplug it. The screen should show "No Pit Probe" within about 2 seconds. A shorted probe or its wiring shows the same message.

**Thermocouple zero, once per board:** push a short piece of bare copper wire into both holes of the thermocouple socket, wait 5 seconds and send `/set?tz=1`. Without this it can read up to 8°F off. It refuses if the socket isn't shorted.

Water on a probe's plug can make a wrong temperature look normal. Don't trust a reading from a wet plug.

## Changes from the v4.3

- The blower gets a steady voltage of up to 11.2V (the v4.3 reached about 12V). Its starting boost rises over half a second.
- The blower starts only after 10 seconds of good pit readings.
- Manual mode also stops when the pit probe fails. A food probe never takes over from the pit probe.
- Changing the units also converts the set temperature. So do the alarm limits, probe offsets and ramp temperatures. The v4.3 left those numbers as they were.
- The set temperature can't be higher than 27°F below the highest pit temperature allowed.
- The "invert fan" setting is ignored, because it would run the blower at 0%.
- **Reset config** happens only if you choose Yes and then press Right. On the v4.3, letting the menu time out on Yes also resets.
- Screen brightness only switches the light on or off, because common I2C boards can't dim.
- Settings are saved to flash about 2 seconds after the last change.
- The serial port runs at 115200 baud instead of 38400, and accepts the one-letter button commands above.
- A probe colder than about -10°F shows as unplugged.
- Impossible settings sent over the serial port are limited or ignored.
- Alarm messages need your own mail server. The original could use a relay that Bryan ran for HeaterMeter owners. The mail and push servers' certificates are checked.
- The Test button only sends messages. The original's also did the alarm's action and setpoint change.
- A link such as `/set?sp=225F` needs the API key or a login, also when there is no password.
- Wireless probes, status LEDs and the raw noise report aren't included.

## What's missing

- The original's alarm scripts. They were Linux programs for the Raspberry Pi. The nearest thing would be calling a web address when an alarm rings
- HTTPS for the HeaterMeter's own page
- A menu on the screen for the probe type, the highest pit temperature and the thermocouple zero. They are on the web page's Configuration tab
- Speed control over a 4-wire fan's own wire. Those fans run by voltage, like the others
- Finding each blower's lowest reliable speed. Set the minimum blower speed yourself, as on the v4.3

## Tests

`tests/run.sh` runs on a PC with bash, g++, Python 3 and the `timeout` command (missing on a stock Mac), no ESP32 needed.

- It puts the original v4.3 source and this port through the same simulated session of cooks, button presses, alarms, commands and probe readings, then checks that the screen text, serial reports and servo positions are identical. Both are built for a PC, so this doesn't reproduce the v4.3 chip itself. The version line, buzzer and diagnostics page aren't compared, and the new safety stops are switched off for this comparison.
- It checks the probe, screen, button and settings code against simulated converters and a screen.
- It runs the whole firmware on a simulated board with a blower, servo and cable, and breaks one thing at a time: probes, fuses, cable shorts, a weak charger, a stuck servo or blower, a frozen program, a fire that goes out. Then it breaks things at random for about an hour of simulated time.
- It serves the real web page from the simulated board and uses it as phones and browsers do: first setup, passwords, every kind of setting, a cook with alarms and ramp mode, both lid detections, saved cooks, power cuts, and good and bad firmware updates. A stand-in mail and push server checks the alarm messages.

The simulation can't show how real parts behave. The tests that need a real board are listed in [SAFETY.md](SAFETY.md#tests-on-a-real-board).
