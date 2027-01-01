# HeaterMeter web page

The page that the ESP32 will serve, in place of LinkMeter on the Raspberry Pi. It keeps the tabs, contents and layout of Bryan Mayland's LinkMeter pages and gives them an iPhone and Mac look, in light and dark.

**It's a preview.** `sim.js` pretends to be the controller and runs a simulated cook. The firmware doesn't serve this page yet.

To try it, open `index.html` in a browser.

| File | What it holds |
| --- | --- |
| `index.html`, `style.css`, `app.js` | The page |
| `data.js` | Probe presets, phone companies and alert sounds from the original pages |
| `sim.js` | The simulated controller. The firmware will replace it with a file that has the same functions |
| `qrcode.min.js` | QR codes, by Sangmin Shim (davidshimjs), MIT License |

## Differences from the original pages

- LED settings, RF12 wireless probes and 5 GHz Wi-Fi are shown but switched off, because the ESP32 board doesn't have them.
- Alarm Scripts (Linux scripts), the raw noise graph and the user CSS tool are left out.
- "AVR Firmware" is called "Firmware", and updates are refused while a setpoint is active.
- On phones, the home page's links are a bar at the bottom.
- Every temperature shows its unit, and changing between °F and °C converts the setpoint, alarm limits, probe offsets and ramp temperatures. The original left the numbers as they were.
- `/set` addresses use the original format, so `fn=`, `al=`, `pc0=` and the rest work as before. `u=F` or `u=C` is new and names the unit, because a setpoint of Off or a percentage doesn't show it.

The original pages are in `openwrt/package/linkmeter`, copyright Bryan Mayland, MIT License.
