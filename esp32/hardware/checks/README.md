# Schematic checks

Checks made on the draft schematic (factory-fitted small parts, the rest through-hole) before board layout. **Nothing has been built, so none of this is a measurement.** Each result is one of:

- **Simulated:** ngspice, in [sims.py](sims.py)
- **Calculated:** worst-case arithmetic from datasheet limits, in [calcs.py](calcs.py), which reads its parts and connections from the schematic
- **Bench only:** can't be settled without a prototype

The chip makers' SPICE models either don't exist or are locked to other simulators. In the simulations each chip is a simple stand-in built from its datasheet numbers.

## Ripple

Simulated with both converters switching, in four cases: typical parts at a 1.5A blower, then cold and aged parts at full blower, half blower and with a stalled servo. The table shows the worst of the four. Ripple is measured from 100kHz to 20MHz.

The converters switch close to the 250kHz at which the ADS1115 samples, so its built-in filter doesn't help. Ripple at its pins is counted in full as reading error.

| Net | Worst ripple | Limit set for this design |
| --- | --- | --- |
| Pit and food probe inputs | 0.04°C | 0.1°C |
| Thermocouple input | under 0.001°C | 0.3°C |
| Thermocouple socket temperature | under 0.001°C | 0.1°C |
| Damper cable current reading | under 1mA | 20mA |
| +3V3A, probe supply | 0.3mV | 5mV |
| +3V3 at the ESP32 | 0.4mV | 20mV |
| +5V | 45mV | 100mV |
| 5V converter output | 62mV | 60mV typical, 150mV worst |
| Blower converter output | 73mV | 60mV typical, 150mV worst |
| Blower + at the RJ45 | 71mV | 150mV |
| 5V converter feedback pin | 10mV | 40mV |
| Blower converter feedback pin | 5mV | 40mV |
| Blower setting, from the 20kHz PWM | 24mV. It could put up to 96mV on the blower | 60mV, and 150mV on the blower |
| Blower fuse trip pin | 5mV | 25mV |
| 15V rail | 383mV | 750mV |
| USB-C jack and cable | 8mV | 150mV |

- **Slower ripple** from the blower motor, Wi-Fi bursts and the buzzer moves a single probe sample by up to 2.3°C, but a full 125ms reading by only 0.02°C.
- **Changed because of this:** L3 (10µH) was added, and C48 (68µF) now sits behind the USB-C circuit. Together they keep the converters' ripple off the charger cable.
- **Assumed until the board is laid out:** 20mV of ground noise at the jacks, 2pF from the blower converter to each probe wire, and 40ns switching edges. We'll repeat this with the real copper.
- **Very cold, worn-out capacitors** are the weak spot. In a separate check with four times the resistance used here, the 15V rail reached 1.0V of ripple. That check was made before C48 was added.

## Changed after the independent review

| Problem | Change | Result |
| --- | --- | --- |
| The power LED's footprint was reversed, so it would never light | Pins swapped to match KiCad's footprint | Traced |
| On a charger too weak for the blower, input transistor Q1 could sit half on and overheat | R80 holds Q1 on until about 7V. New D2, R3 and R4 values | Heat in Q1 falls from 3.5W to 0.05W (simulated) |
| Blower fuse limit could be as low as 1.43A, under the largest blower's 1.5A | R22 is 158k instead of 150k | 1.53A at the lowest (calculated) |
| Thermocouple error from the converter's offset was understated | Corrected to 4.6°C at worst. The firmware must store a one-time zero | 0.5°C after that (calculated) |
| Start-up simulation left out the converters' output capacitors | Added | Input current peaked at 2.1A from 15V and 3.0A from 20V in that version (simulated) |
| A sudden blower stop could come close to tripping its fuse | Firmware must keep the setting at 11.2V or less | 0.34V to spare (calculated) |
| Heatsinks and sockets were missing from the parts list | Added | |

## Heat

At 65°C inside the case. "Used" is the share of the allowed temperature rise in the worst fault or short peak. Every other part is under 50%. `calcs.py` prints the full table.

| Part and case | Temperature | Limit | Used | Action |
| --- | --- | --- | --- | --- |
| U4, blower overloaded | shuts off near 155°C | 125°C | **over** | Protects itself and stays off |
| U7, servo stalled hard | shuts off near 155°C | 125°C | **over** | Protects itself and stays off. Firmware also turns it off |
| ESP32 board's 3.3V regulator, radio transmitting nonstop | 130°C | 125°C | **108%, over** | Only happens in a radio test. Don't run one in the case |
| RJ45 contact at 1.5A | | 1.5A near room temperature | **at max, over in a hot case** | We found no RJ45 jack rated higher. Hold the blower to 1.2A on average |
| ESP32 module | 65°C air | 65°C air | **at max** | Measure the air in the case |
| U3, blower converter without its heatsink | 117°C | 125°C | **87%** | Fit the heatsink |
| U3 with its heatsink | 97°C | 125°C | 54% | None needed |
| ESP32 board's 3.3V regulator, normal Wi-Fi | 102°C | 125°C | 62% | Leave air space over it |
| U4, 1.5A blower at full speed | 102°C | 125°C | 61% | Wide copper at its pins. 39% at 1.2A |
| U12, USB-C chip at 3A | 81°C | 125°C | 26% | Wide copper on its heat pads |
| Q1, weak supply | 127°C | 175°C | 56% | Uses a 1W allowance. The simulation shows 0.2W or less |

Most of these depend on datasheet figures for a standard test board, and a few on assumed ones, so they need measuring.

## Results by area

| Area | Result | How |
| --- | --- | --- |
| KiCad rule check, and every pin against the intended design | 0 errors, 590 pins match | KiCad |
| Rail voltages, trip points and current limits with part tolerances | All inside limits | Calculated |
| Power budget | 25.3W with a 1.5A blower and every other peak, from a 30W charger. A stalled servo on top makes 33W, and the charger could shut off | Calculated |
| USB-C request | All four settings stay inside TI's ranges for 15V, at least 2A, up to 3A. A charger without 15V leaves the unit off | Calculated, needs a bench test |
| Voltage and power in the resistors and capacitors | All inside limits. Highest capacitor is at 45% of its rated voltage in normal use and 60% with one fault | Calculated |
| Electrolytic capacitor life at 65°C | 4.6 years of nonstop running | Calculated |
| Logic levels between chips | At least 0.35V of margin | Calculated |
| Start-up from 15V, and from 21V if the charger or U12 is faulty | All inside limits. Input current peaks at 2.2A from 15V and 3.0A from 21V, limit 3A. A 9V charger stays disconnected | Simulated |
| Weak chargers, 1A and 1.25A, with the blower at full | Q1 stays cool. The input sags to about 6.4V, so U12 will probably cut the power first (TI staff give about 11.5V for a sister chip) and the unit may restart over and over | Simulated without U12's cutoff, needs a bench test |
| Converter switch failed short | Pin 5 reaches 13.3V, limit 13.5V. It passes only if the fuse opens in the 8µs that TI gives as typical | Simulated |
| Blower pin shorted to RJ45 pins 3, 6 and 7 | Every chip pin stays inside its limits | Simulated |
| **RJ45 pin 5 shorted to ground** | **Pin 5 dips to -1.2V for a few microseconds. U4 is rated to -0.3V.** D8 and C23 are the protection TI recommends | Simulated, needs a bench test |
| 1.7A blower switched on and off | Output rises by up to 0.23V, not enough to trip the fuse | Simulated |
| 8kV ESD into probe, tach, servo and thermocouple pins | Chip pins stay inside limits | Simulated, simple clamp model |
| Screen I2C edges | Under 1µs up to 200pF of cable at 100kHz | Simulated |

## Bench only

1. Stability of both converters. The chip's internal compensation limits which output capacitors work.
2. Real temperatures of U1, U3, U4, the RJ45 contacts and the ESP32 board in the closed case.
3. The fuses' overvoltage cutoff time.
4. ESD on the finished board.
5. Each RJ45 short with real cables and blowers.
6. The heartbeat timer's length at 3.3V.
7. Wet probe jacks, and grounded thermocouples on several chargers.
8. The 15V request with several chargers and cables, including 15V at 2A, weaker ones, and 5V-only and 9V-only ones.

## Running them

`python3 calcs.py` needs only Python. `python3 sims.py` needs ngspice and numpy, and takes about a minute. Add `ripple`, `start`, `steps`, `faults`, `esd` or `bus` to run one group.
