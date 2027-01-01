# HeaterMeter web page

The page that the ESP32 serves, in place of LinkMeter on the Raspberry Pi. It keeps the tabs, contents and layout of Bryan Mayland's LinkMeter pages and gives them an iPhone and Mac look, in light and dark.

To try it without a HeaterMeter, open `index.html` in a browser. There, `sim.js` pretends to be the controller and runs a simulated cook.

After changing any file here, run `python3 build.py`. It packs the pages into `../HeaterMeterESP32/webpages.h`, with `device.js` in place of `sim.js`.

| File | What it holds |
| --- | --- |
| `index.html`, `style.css`, `app.js` | The page |
| `data.js` | Probe presets, phone companies and alert sounds from the original pages |
| `device.js` | Talks to the real controller |
| `sim.js` | The simulated controller, with the same functions |
| `setup.html` | The Wi-Fi setup page for a new board |
| `build.py` | Packs the pages for the firmware |
| `qrcode.min.js` | QR codes, by Sangmin Shim (davidshimjs), MIT License |

## Differences from the original pages

- Downloading firmware from the internet is shown but switched off, because the firmware can't do it yet.
- The mail server is set on the Alarms tab, which also shows what happened to the last message. The original had a separate SMTP Client page.
- LED settings, RF12 wireless probes and 5 GHz Wi-Fi are shown but switched off, because the ESP32 board doesn't have them.
- Alarm Scripts (Linux scripts), the raw noise graph and the user CSS tool are left out.
- "AVR Firmware" is called "Firmware", and updates are refused while a setpoint is active.
- On phones, the home page's links are a bar at the bottom.
- Every temperature shows its unit, and changing between °F and °C converts the setpoint, alarm limits, probe offsets and ramp temperatures. The original left the numbers as they were.
- `/set` addresses use the original format, so `fn=`, `al=`, `pc0=` and the rest work as before. `u=F` or `u=C` is new and names the unit, because a setpoint of Off or a percentage doesn't show it. An address can have at most 512 characters. The full configuration is therefore a link to the page, which asks before it restores the settings.

The original pages are in `openwrt/package/linkmeter`, copyright Bryan Mayland, MIT License.
