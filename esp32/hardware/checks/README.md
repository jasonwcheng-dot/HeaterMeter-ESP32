# Schematic checks

Checks made on the draft schematic before board layout. **Nothing has been built, so none of this is a measurement.** Each result is one of:

- **Simulated:** ngspice, in [sims.py](sims.py)
- **Calculated:** worst-case arithmetic from datasheet limits, in [calcs.py](calcs.py), which reads its parts and connections from the schematic
- **Bench only:** can't be settled without a prototype

The chip makers' SPICE models either don't exist or are locked to other simulators. In the simulations each chip is a simple stand-in built from its datasheet numbers.

## Fixed

| Problem | Change | Result |
| --- | --- | --- |
| 5V converter had 7µF at its input. TI asks for 10µF, and USB allows no more than 10µF at plug-in | Added slow-start transistor Q1 with 20µF behind it. USB sees 6µF | Input ripple falls from 322mV to 74mV. The current that charges the 20µF peaks below 0.3A (simulated) |
| If the blower converter failed while the blower ran slowly, pin 5 could reach 15.2V. The limit is 13.5V. The surge could also pass the fuse chip's own 20V limit | Two 100µF capacitors on the converter's output, with a 4.7k resistor to drain them. Fuse trips at 12.8V instead of 13.1V. Highest blower setting is 11.7V instead of 12V | Pin 5 peaks at 13.3V, and the fuse sees 17.1V (simulated, fuse opening in 3µs). It just holds if the fuse takes 5µs (13.48V) |
| The same failure in the 5V converter put 20.0V on its fuses, right at their limit | One 100µF capacitor on its output | 17.1V at the fuses, 6.3V on the 5V rail (simulated) |
| U3 and U5 reached 95% and 90% of their allowed heat | Changed from LMR33630-Q1 to LM61430-Q1. It wastes less power and is rated to 150°C instead of 125°C | 37% and 36% (calculated) |
| Up to 3A in RJ45 pin 4 on old dampers, with nothing measuring it | Both fuses now report into one reading: the total current in the cable | The firmware must turn the servo off within 1 second. **The board alone doesn't stop this** |
| Input capacitance after 15V is agreed would have passed the 100µF USB limit | C4 is 47µF instead of 68µF | 96µF at worst (calculated) |
| Tach pin could reach 3.5V with 12V on pin 7, close to the ESP32's 3.6V limit | Series resistor is 47k instead of 10k | 3.49V, with a fifth of the current (simulated) |
| GPIO18 can pulse high at power-up into a fault pin that is pulling low | Added 1k in series | 3.3mA, limit 10mA (calculated) |
| R55 was a small resistor for a 12V short on the servo signal | 1206 size, 0.5W | 174mW, 37% of its rating at that temperature (calculated) |
| Q2 reached 63% of its allowed heat with the fan wire shorted to 12V | Sense resistor is 82 ohm instead of 56 | 48% (calculated) |
| Small resistors that drain the supplies worked at up to 67% of their usable power in a fault | R17 and R29 are 1206 size, 0.5W | Under 15% (calculated) |
| 5V fuse limit was close to the peak load | R19 is 75k instead of 88.7k | 1.08A at the lowest, against a 0.74A peak (calculated) |
| A shorted screen cable made its power switch overheat and retry forever | Fault and enable signals now go to the ESP32 | The firmware can turn it off |
| Screen power switch could cut in below the screen's 0.3A budget | Limit raised to about 0.35A | 314mA at the lowest (calculated) |

## Heat

At 65°C inside the case. "Used" is the share of the allowed temperature rise in the worst fault or short peak. Every other chip, transistor, inductor and diode is under 50%. `calcs.py` prints the full table.

| Part and case | Power | Temperature | Limit | Used | Action |
| --- | --- | --- | --- | --- | --- |
| U11, servo stalled hard | 3.2W | shuts off near 160°C | 125°C | **over** | Protects itself and stays off. Firmware also turns it off. Copper noted on the schematic |
| U6, blower overloaded | up to 10.6W | shuts off near 160°C | 125°C | **over** | Protects itself and stays off. Copper noted on the schematic |
| U17, screen cable shorted | 2.1W | shuts off, then retries | 125°C | **over** | Protects itself. The firmware sees the fault and turns it off |
| ESP32 board's 3.3V regulator, radio transmitting nonstop | 0.64W | 139°C | 125°C | **124%, over** | Only happens in a radio test. Don't run one in the case |
| RJ45 contact at 1.5A | | | 1.5A near room temperature | **at max, over in a hot case** | We found no RJ45 jack rated higher. Hold the blower to 1.2A on average |
| ESP32 module | | 65°C air | 65°C air | **at max** | Measure the air in the case. Known issue with this board version |
| ESP32 board's 3.3V regulator, normal Wi-Fi | 0.38W | 109°C | 125°C | 73% | Leave air space over it |
| F1, input fuse | 2.1A | | 3.4A usable | 62% | None needed. Raised from 4A to 5A |

While limiting current, this kind of fuse turns the excess into heat until it shuts off. Some fuses switch off after a set delay instead, but the TI one we found (TPS25982) can't limit below 2A. In normal use U6 is at 15% or less and U11 at 5%.

## Results by area

| Area | Result | How |
| --- | --- | --- |
| KiCad rule check, and every pin against the intended design | 0 errors, 684 pins match | KiCad |
| Rail voltages, trip points and current limits with part tolerances | All inside limits | Calculated |
| Power budget | 23.6W with a 1.5A blower and every other peak, from a 30W charger. A stalled servo on top makes 29.7W. With the blower also at its fuse limit it is 35W, and the charger would shut off. The firmware must not move the servo at full blower power | Calculated |
| Weak 5V source | +5V stays above 4.2V, enough for the ESP32, but USB data may drop out. A plain 0.5A USB port can brown out when Wi-Fi and the screen peak together | Calculated |
| Voltage and power in the 94 fitted resistors and 71 capacitors | All inside limits. Highest capacitor is at 49% of its rated voltage in normal use and 69% with one fault | Calculated |
| Logic levels between the ESP32, watchdog, gates, fuses, buffer, buttons and tach | At least 0.35V of margin. The heartbeat's 0.6V rests on the ESP32's typical drive strength | Calculated |
| Power-up, reset, stuck pins, lost firmware | Blower and servo stay off or turn off within 0.25 seconds | Logic model |
| 12V shorted to RJ45 pins 3, 6 and 7 | Every chip pin stays inside its limits | Simulated |
| RJ45 pin 5 shorted to ground | Pin 5 dips to about -0.9V for a few microseconds. U6 is rated to -0.3V. Clamp diode D5 is TI's recommended protection for this | Simulated, needs a bench test |
| 8kV ESD into probe, tach, button, servo and thermocouple pins | Chip pins stay inside limits | Simulated, simple clamp model |
| Screen I2C edges | Under 1µs up to 200pF of cable at 100kHz. Not fast enough for 400kHz | Simulated |

## Bench only

1. Stability of both converters, and their voltage dip and overshoot when the load changes. The blower fuse trips as little as 0.39V above the highest setting, so check that switching off a 1.5A blower doesn't trip it.
2. Real temperatures of U3, U5, the RJ45 contacts and the ESP32 board in the closed case, and the hottest weather that keeps the case air under 65°C.
3. The fuse's overvoltage cutoff time. TI gives only a typical 2µs.
4. ESD on the finished board. The fan speed output (pin 1) is the weakest pin.
5. Each RJ45 short with real cables and blowers.
6. Whether the two fuses' current readings add correctly, including with the blower fuse unpowered. TI doesn't describe this. Removing R46 separates them.
7. Wet probe jacks, and grounded thermocouples on several chargers.

## Running them

`python3 calcs.py` needs only Python. `python3 sims.py` needs ngspice and numpy.
