# Schematic and layout checks

Checks made on the draft schematic (factory-fitted surface-mount parts, with the connectors, large capacitors, screen and buttons soldered by hand), then on the copper of the draft layout. **Nothing has been built, so none of this is a measurement.** Each result is one of:

- **Simulated:** ngspice, in [sims.py](sims.py)
- **Calculated:** worst-case arithmetic from datasheet limits, in [calcs.py](calcs.py), which reads its parts and connections from the schematic
- **On the layout:** the same methods applied to the board file's real copper, in [layout/](layout)
- **Bench only:** can't be settled without a prototype

The chip makers' SPICE models either don't exist or are locked to other simulators. In the simulations each chip is a simple stand-in built from its datasheet numbers.

## Ripple

Simulated with both converters switching, in four cases: typical parts at a 1.5A blower, then cold and aged parts at full blower, half blower and with a stalled servo. The table shows the worst of the four. Ripple is measured from 100kHz to 20MHz.

The converters switch at 456 to 684kHz, which includes twice the ADS1115's 250kHz sampling rate, so its built-in filter may not help. Ripple at its pins is counted in full as reading error.

| Net | Worst ripple | Limit set for this design |
| --- | --- | --- |
| Pit and food probe inputs | 0.04°C | 0.1°C |
| Thermocouple input | under 0.001°C | 0.3°C |
| Thermocouple socket temperature | under 0.001°C | 0.1°C |
| Damper cable current reading | under 1mA | 20mA |
| +3V3A, probe supply | 0.1mV | 5mV |
| +3V3 at the ESP32 | under 0.1mV | 20mV |
| +5V | 8mV | 100mV |
| 5V converter output | 15mV | 60mV typical, 150mV worst |
| Blower converter output | 14mV | 60mV typical, 150mV worst |
| Blower + at the RJ45 | 14mV | 150mV |
| 5V converter feedback pin | 2mV | 40mV |
| Blower converter feedback pin | 1mV | 40mV |
| Blower setting, from the 20kHz PWM | 21mV. It could put up to 84mV on the blower | 60mV, and 150mV on the blower |
| Blower fuse trip pin | 2mV | 25mV |
| 15V rail | 121mV | 750mV |
| USB-C jack and cable | under 1mV | 150mV |

- **Slower ripple** from the blower motor, Wi-Fi bursts and the buzzer moves a single probe sample by up to 2.3°C, but a full 125ms reading by only 0.02°C.
- **Changed because of this:** L3 (10µH) was added, and C48 (68µF) now sits behind the USB-C circuit. Together they keep the converters' ripple off the charger cable.
- **Repeated with the layout's copper resistance:** nothing moved past a limit. Still assumed are 20mV of ground noise at the jacks, 2pF from the blower converter to each probe wire, and 6 to 9ns switching edges. The first two should be higher than what this layout gives.
- **Spikes shorter than about 20ns** at each switching edge aren't counted in the table. Look for them on the bench.

## Changed for the new converters

The two LM2676 converters and their heatsinks were replaced by factory-fitted TPS54331 chips. All checks were repeated. The three electronic fuses were then changed from TPS25921 to TPS259631, because Mouser and Digi-Key had none of the first. The new chip has the same pins plus a heat pad.

| Problem | Change | Result |
| --- | --- | --- |
| The new chip keeps running at low input, so a weak charger could pull the 15V rail down until Q1 overheated (4W) | R92 and R93 stop the blower converter below about 9V | 0.04W in Q1, and the 5V supply keeps running (simulated) |
| A sudden blower stop could raise the output by more than 0.3V | Faster control loop: R91 is 180k | 0.19V at 1.7A (simulated) |
| Leakage in the converters' diodes grows with heat and could have run away | D4 and D6 are now the PDS560, with far less leakage when hot. Leakage is in the heat calculation | 113°C with everything running, limit 150°C (simulated on the layout) |
| The first small transistor chosen was too slow for the screen's signals | BSS138 for Q3 and Q5 to Q7 | Rise time under 0.8µs with 200pF of cable (simulated) |
| The 4-wire fan output had no margin against ESD | R96 and C69 | 34V at Q3, which is rated 50V (simulated) |
| The 5V converter could overshoot if it started while the 15V rail was still rising | R94 and R95 hold it off until about 7V | 5.2V of output needs less than its full duty from there (calculated) |

The last four rows came from a separate reviewer who checked the new circuit against the datasheets.

**Control loops (calculated).** Phase margin is at least 55° and gain margin at least 16dB, across new and worn-out capacitors, all loads and chip spread. The model uses TI's typical figures, so this still needs a bench test.

## Changed after the independent review

These were found on the earlier version with LM2676 converters.

| Problem | Change | Result |
| --- | --- | --- |
| The power LED's footprint was reversed, so it would never light | Pins swapped to match KiCad's footprint | Traced |
| On a charger too weak for the blower, input transistor Q1 could sit half on and overheat | R80 holds Q1 on until about 7V. New D2, R3 and R4 values | Heat in Q1 falls from 3.5W to 0.05W (simulated) |
| Blower fuse limit could be as low as 1.43A, under the largest blower's 1.5A | R22 sets 1.7A (now 510 ohm with the TPS259631) | 1.61A at the lowest (calculated) |
| Thermocouple error from the converter's offset was understated | Corrected to 4.6°C at worst. The firmware must store a one-time zero | 0.5°C after that (calculated) |
| Start-up simulation left out the converters' output capacitors | Added | Input current peaked at 2.1A from 15V and 3.0A from 20V in that version (simulated) |
| A sudden blower stop could come close to tripping its fuse | Firmware must keep the setting at 11.2V or less | 0.38V to spare (calculated) |
| Heatsinks and sockets were missing from the parts list | Added | |

## Heat

Each part by itself, at 65°C inside the case. The next section heats everything at once. "Used" is the share of the allowed temperature rise in the worst fault or short peak. Every other part is under 50%. `calcs.py` prints the full table.

| Part and case | Temperature | Limit | Used | Action |
| --- | --- | --- | --- | --- |
| U4, blower overloaded | shuts off near 155°C | 125°C | **over** | Protects itself and retries. Firmware must turn it off |
| U7, servo stalled hard | shuts off near 155°C | 125°C | **over** | Protects itself and retries. Firmware must turn it off |
| ESP32 board's 3.3V regulator, radio transmitting nonstop | 130°C | 125°C | **108%, over** | Only happens in a radio test. Don't run one in the case |
| RJ45 contact at 1.5A | | 1.5A near room temperature | **at max, over in a hot case** | We found no RJ45 jack rated higher. Hold the blower to 1.2A on average |
| ESP32 module | 65°C air | 65°C air | **at max** | Measure the air in the case |
| U1, 5V converter, servo stalled | 106°C | 125°C | 68% | Copper and holes under its heat pad |
| U3, blower converter | 107°C | 125°C | 70% | Copper and holes under its heat pad |
| ESP32 board's 3.3V regulator, normal Wi-Fi | 102°C | 125°C | 62% | Leave air space over it |
| U4, 1.5A blower at full speed | 81°C | 125°C | 26% | Copper and holes under its heat pad |
| D14, servo diode, servo stalled | 107°C | 150°C | 50% | Wide copper at its pads |
| U12, USB-C chip at 3A | 80°C | 125°C | 25% | Wide copper on its heat pads |
| Q1, weak supply | 115°C | 175°C | 45% | Uses a 1W allowance. The simulation shows 0.2W or less |

Most of these depend on datasheet figures for a standard test board, and a few on assumed ones, so they need measuring.

## On the layout

All of this is calculation or simulation on the board file's copper. The tools are rough, so trust the size of a margin and not its last digit.

| Check | Result | Limit |
| --- | --- | --- |
| KiCad rule check and comparison with the schematic | 0 errors, nothing unconnected. 8 warnings: 4 for labels under parts that overhang the edge, 1 for a label line that crosses a pad, 1 for larger holes than the library's under U12, 2 for USB data pads left unused on purpose | 0 errors |
| Voltage lost in the copper, 21 power paths at 0.5 to 3A | 73mV at worst, in the 15V supply from the fuse to Q1. The blower's path at 2A loses 37mV from its fuse to the jack | |
| Most current through one hole | 1.0A, in a 0.4mm hole | |
| Temperature, everything on, 1.5A blower nonstop, 1oz copper on all layers | D6 106°C, U3 106°C, L2 97°C, probe area 72°C | 150, 125, 125°C |
| The same, with three times the diode leakage and 20% less cooling | D6 115°C, U3 111°C, L2 103°C | 150, 125, 125°C |
| That worse case with 0.5oz inner copper | D6 127°C, U3 119°C | 150, 125°C |
| **Servo stalled and blower at its fuse limit, nonstop** | **D4 settles near 144°C, U1 at 136°C and U3 at 134°C, over the chips' limit.** In the worse case leakage in D4 and D6 grows with heat and never settles | Firmware must cut the servo within 1 second. The watchdog cuts both if the firmware stops |
| Digital tracks against their edge speed | At most 0.5 of the length where reflections start to matter | 1 |
| I2C rise time | 0.26µs | 1µs |
| Quiet tracks beside busy ones | At most 5.5mm within 1mm of each other | |
| ESD, distance from a cable pin to its protection | 2 to 11mm, with a ground hole within 1.6mm | 16mm |
| Radiation from each converter's input loop at 3m | About 22dB below the FCC class B line | 6dB below |

- **The screen is in the heat figures** as a cover that cuts the cooling of the board behind it to under a third.
- **The radiation figure is an estimate of one source.** Cables usually radiate more than the board. Only a measurement can show that a finished unit meets a rule.
- **Diode leakage is partly assumed.** The first temperature row takes 10mA at 125°C for our 15V. The maker's maximum is 30mA at 125°C, but at 60V. The worse case uses that figure. The ESP32 board is counted as 0.6W going into this board, also assumed.

## Manufacturing and assembly

Measured on the board file, against the limits JLCPCB publishes for a standard four-layer board.

| Item | This board | Limit |
| --- | --- | --- |
| Smallest hole | 0.3mm | 0.2mm |
| Hole to hole, edge to edge | 0.3mm | 0.2mm |
| Narrowest track | 0.2mm | 0.09mm |
| Copper to copper | 0.25mm around the copper areas, 0.19mm between tracks, 0.12mm at the USB-C jack and U12 | 0.09mm |
| Copper to the board's edge | 0.3mm | 0.2mm |
| Copper ring around a part's hole | 0.15mm at the USB-C jack, more elsewhere. The heat-pad holes under U12 have 0.1mm | 0.15mm |
| Printed text | 1.0mm high, 0.15mm lines | 1.0mm, 0.15mm |
| Holes in solder pads | None, except the heat pads under U1 to U4, U7 and U12 | |

- **Heat pads:** the holes under those chips can draw solder away. Order them filled and capped if the price is right. Otherwise expect some voids.
- **Factory parts** are all on the back of the unit, which is KiCad's front (F.Cu). Three alignment marks are there for the machine. No factory part is on the side with the screen. The USB-C jack overhangs the edge by 2.5mm, so ask the assembler whether the board needs rails.
- **Check the placement preview before paying.** The rotations are KiCad's, and JLCPCB's library often turns the same part another way. Compare pin 1 and cathodes with the assembly drawing, first for every chip (U1 to U10, U12, U13), every transistor (Q1 to Q8), every diode, and J1.
- **Hand soldering:** the legs of the screen, buttons and power light are soldered from the parts side, where the nearest part is 1.6mm or more away. Use a fine tip there. The other joints are on the screen's side, and five of those parts sit under the screen, so [the order matters](../README.md#soldering-order). Ground pins have four copper spokes, so use an iron with some power behind it. No part bodies overlap.
- **Bending:** pressing a button bends the board a little, which can crack ceramic capacitors. The nearest one, C46, is 1.8mm from SW4's leg. C64 is 1.4mm from the board's edge, so have the outline routed, not V-scored.
- **Parts without a printed name** had no room for one. The assembly drawing names every part.

## Results by area

| Area | Result | How |
| --- | --- | --- |
| KiCad rule check, and every pin against the intended design | 0 errors, 678 pins match | KiCad |
| Rail voltages, trip points and current limits with part tolerances | All inside limits | Calculated |
| Power budget | 24.3W with a 1.5A blower and every other peak, from a 30W charger. A stalled servo on top makes 31W, and the charger could shut off | Calculated |
| USB-C request | All four settings stay inside TI's ranges for 15V, at least 2A, up to 3A. A charger without 15V leaves the unit off | Calculated, needs a bench test |
| Voltage and power in the resistors and capacitors | All inside limits. Highest capacitor is at 48% of its rated voltage in normal use and 78% with one fault | Calculated |
| Electrolytic capacitor life at 65°C | 4.6 years of nonstop running | Calculated |
| Logic levels between chips | At least 0.23V of margin | Calculated |
| Start-up from 15V, and from 21V if the charger or U12 is faulty | All inside limits. Input current peaks at 1.1A from 15V and 1.6A from 21V, limit 3A. A 9V charger stays disconnected | Simulated |
| Weak chargers, 1A and 1.25A, with the blower at full | Q1 stays cool and the 5V supply holds, while the blower converter stops and restarts. The input sags to about 9V, so U12 may cut the power first (TI staff give about 11.5V for a sister chip), and the unit may restart over and over | Simulated without U12's cutoff, needs a bench test |
| Converter switch failed short | Pin 5 reaches 13.0V with the 1.3µs that TI gives as typical, and 13.1V if the fuse takes 8µs. Limit 13.5V | Simulated |
| Blower pin shorted to RJ45 pins 3, 6 and 7 | Every chip pin stays inside its limits | Simulated |
| **RJ45 pin 5 shorted to ground** | **Pin 5 dips to -1.3V for a few microseconds. U4 is rated to -0.3V.** D8 and C23 are the protection TI recommends | Simulated, needs a bench test |
| 1.7A blower switched on and off | Output rises by up to 0.19V, not enough to trip the fuse | Simulated |
| 8kV ESD into probe, tach, servo and thermocouple pins | Chip pins stay inside limits | Simulated, simple clamp model |
| Screen I2C edges | Under 1µs with up to 200pF on the line at 100kHz. The screen is now on this board, with far less | Simulated |

## Bench only

1. Stability of both converters, with new and aged output capacitors.
2. Real temperatures of U1, U3, U4, the RJ45 contacts and the ESP32 board in the closed case.
3. The fuses' overvoltage cutoff time.
4. ESD on the finished board.
5. Each RJ45 short with real cables and blowers.
6. The heartbeat timer's length at 3.3V.
7. Wet probe jacks, and grounded thermocouples on several chargers.
8. The 15V request with several chargers and cables, including 15V at 2A, weaker ones, and 5V-only and 9V-only ones.

## Running them

`layout/dump.py` reads the board file with KiCad's Python and writes `geo.json`. `layout/make.py` prints the manufacturing and assembly numbers, also with KiCad's Python. Then, in the same folder, `power.py`, `signals.py` and `heat.py` (`S=.5` for a quick run). Rerun them after any layout change.

`python3 calcs.py` needs only Python. `python3 sims.py` needs ngspice and numpy, and takes about a minute. Add `ripple`, `start`, `steps`, `faults`, `esd` or `bus` to run one group.
