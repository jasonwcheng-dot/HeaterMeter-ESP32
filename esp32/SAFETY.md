# Safety stops and warnings

What the firmware does when something goes wrong, and how to check it on a real board. The code is in `HeaterMeterESP32/safety.cpp` (the pit) and `HeaterMeterESP32/outputs.cpp` (blower, servo and supply). `tests/faults.cpp` tests all of this in simulation.

> This is not a certified safety device. It makes an unattended fire less risky, not safe.

## What stops the blower and closes the damper

| Screen | When | Starts again |
| --- | --- | --- |
| NO PIT PROBE | The pit probe is unplugged, broken or shorted. Off within 2 seconds, in manual mode too | By itself after 10 seconds of good readings |
| PIT IS TOO HOT | The pit stays above the highest temperature allowed for 3 seconds. 550°F with a thermistor, 752°F with a thermocouple, adjustable from 200°F to 572°F or 896°F | After a button press, once the pit is below the limit. It sounds again when that is so. A power cut doesn't clear it |
| KEPT RESTARTING | The program crashed three times within 10 minutes | After a button press. A power cut doesn't clear it |
| PIT NOT HEATING | 20 minutes at full output without a 5°F rise. It can take up to about an hour if the reading swings a lot. The fire is out, or the probe isn't in the pit. Above 250°F it only warns at first, because the pit may just be at its maximum. It stops if nobody presses a button within 10 minutes | After a button press |
| PIT TEMP DROPPED | The temperature fell by 50°F within about a minute and then didn't rise again in 10 minutes. The probe fell out, or the lid is still open | After a button press |
| PIT HAS COOLED | After a power cut, the pit is more than 50°F below a set temperature it had already reached | After a button press, or by itself if the pit warms up |

The pit probe always controls the blower. If it is switched off in the settings, that counts as no probe.

**The damper can't always close.** It stays where it was without power, and while DAMPER FAULT, CABLE FAULT or CURRENT SENSOR keeps the servo off.

## Electrical faults

| Screen | When | What it does |
| --- | --- | --- |
| BLOWER FAULT | The blower's fuse trips, the current passes 1.55A, or the cable pulls its voltage down | Blower off, then three more tries, each with a slower start. After that it waits for a button |
| DAMPER FAULT | The servo's fuse trips, or the cable carries more than 1.4A because of the servo | Servo off, then three more tries. The blower keeps working |
| CABLE FAULT | Voltage on the blower wire while the blower is off | Blower and servo off until it's gone |
| CHARGER TOO WEAK | The 15V supply is missing or sags below 13V | The blower slows down first, then stops |
| CURRENT SENSOR | No cable current readings | Servo off, blower at 8V or less |
| NO BLOWER FOUND | The blower draws no current for 5 seconds at 8V or more, or during about five starts | Warns only. If you use just a damper, press a button once and it stays quiet |
| BLOWER IS STUCK | A blower with a speed signal hasn't turned for 5 seconds of running. A blower without that signal can't be checked | Warns only |

Any button silences a warning. It sounds again after 5 minutes if the fault is still there, and the screen keeps showing it. Turning the unit off (hold Left) silences everything.

## How it works

- One loop reads the probes, runs the control and drives the outputs every 5ms. It runs ahead of the screen, buttons and serial port, so those can't hold it up for more than about 0.05 seconds.
- That loop alone sends the signal that keeps the board's watchdog chip satisfied. If it stops, the chip cuts the blower and servo within half a second. The ESP32 restarts itself after 5 seconds.
- The blower always starts at its lowest voltage, rises to full over half a second to get it turning, then goes to its setting.
- The voltage converter regulates itself. The firmware only checks the result. A program that kept correcting the voltage could push harder into a shorted cable.
- The blower averages at most 1.2A. A larger one is slowed until it does.
- A blower using a lot of power slows for a moment whenever the servo has to move.

## Tests on a real board

None of these have been done yet. Do them on a bench, away from any fire, in this order. Use a meter or oscilloscope where it says measure.

1. **No blower or servo connected.** Measure GPIO 13 and 21 during power-up and restarts. They must stay low until the pit probe has read well for 10 seconds (GPIO 13) or about a second has passed (GPIO 21). The heartbeat on GPIO 14 must change every 5ms.
2. **Blower voltage.** With a resistor as the load (20 ohm, 10W), set 0, 1, 50 and 100%. Measure 0, about 5.1, 8.1 and 11.2V on RJ45 pin 5.
3. **Frozen program.** Send `/freeze` over the serial port while the blower runs. Both outputs must go off within half a second, and the ESP32 must restart after about 5 seconds. Do it three times within 10 minutes: it must then stay off and show KEPT RESTARTING.
4. **Real blower.** Measure the current at the start and at full speed. Compare it with the `HMOU` report.
5. **Servo.** Check both end positions. Then step the blower from 0 to 100% and watch for twitching.
6. **Faults.** Unplug the pit probe, unplug the blower, hold the servo, block the blower, and short pin 5 to 4, 3 to 4, then 3 to 5. Each must end as in the tables above.
7. **Chargers.** With a good charger and the largest blower at full speed, check that `HMOU` shows more than 13.5V for the 15V supply. Then try a 5V-only charger and a 20W one.
8. **Power cut** during a simulated cook. The graph must come back.
9. **Wi-Fi.** With a resistor as the load, run the blower at 50% and watch GPIO 14 and the blower voltage while you save a 24-hour log, change settings, search for networks, log in, send alarm messages and load the page from several phones. Do it again while the 24-hour log is copied to flash, which happens every 5 minutes. The heartbeat must never pause long enough to stop the blower.
10. **Alarm messages.** Send a test by email and push with the setup network open, and check the free memory (`heap_caps_get_largest_free_block`) and the sending task's stack meanwhile. Encryption needs about 45KB by estimate.
11. **Router.** Switch the router off and on during a simulated cook. The cook must go on, and the page must come back.
12. **Firmware update** with the setpoint Off. Then try one that is cut off halfway: the old version must still start.
13. **First cook**, attended the whole time.
