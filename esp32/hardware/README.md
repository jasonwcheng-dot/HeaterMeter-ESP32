# Daughter board design (draft)

**Status: draft schematic. There is no PCB yet, and nothing here has been built or tested.** Calculated values are marked.

- [Schematic (PDF)](schematic.pdf)
- [KiCad 9 project](kicad/heatermeter-daughter.kicad_sch)
- [Parts list](kicad/bom.csv)
- [Schematic checks and simulations](checks/README.md)

The ESP32-S3-DevKitC-1 plugs into this board. The board holds the probe jacks, thermocouple amplifier, RJ45 jack, USB-C power and blower supply.

![Board floor plan](floorplan.png)

## Where the USB-C goes

**On the daughter board, next to the RJ45, at the opposite end from the probes.** The original v4.3 board puts its power jack beside the RJ45 and its probe jacks at the far end too.

- **It can't be the ESP32 board's own USB port.** The blower needs up to 12V, and that port only accepts 5V. The daughter board's USB-C asks the charger for 15V.
- **It must be far from the thermocouple jack.** The amplifier measures the temperature at its own end of the thermocouple. Heat from the power parts would shift the pit reading.
- **One port does both jobs.** Its data wires go to the ESP32's USB pins, so the same port can load firmware. The ESP32 board's own two ports stay inside the case.

## Blocks

| Block | Part | Notes |
| --- | --- | --- |
| 15V request | TI TPS25730A | Asks for 15V at 2A using resistors, no programming needed |
| USB data protection | TI TPD2S703-Q1 | Disconnects the data lines if they touch 15V |
| 5V supply | TI LM61430-Q1 | Runs before the 15V switch, so the screen and probes work on any USB-C source. A slow-start transistor (Q1) keeps the plug-in load inside the USB limit |
| 5V electronic fuse | TI TPS25940A-Q1 | Cuts off at about 5.9V, limits to 1.2A, and blocks power coming back from the ESP32 board |
| Blower supply | TI LM61430-Q1 | 4.3 to 11.7V, 1.5A peak. Starts above about 13.3V input, stops below about 9.6V |
| Blower electronic fuse | TI TPS25940L-Q1 | Cuts off at about 12.8V, limits to 1.8A, reports current |
| Servo electronic fuse | TI TPS25940L-Q1 | Limits to 1A, reports current. Survives 12V from the blower wire |
| Watchdog | TI TPS3431-Q1, SN74LVC1G175B-Q1, 2 x SN74LVC1G08-Q1 | Turns the blower and servo off if the firmware stops |
| Thermocouple | Analog Devices AD8495CRMZ | Same amplifier family as the v4.3 |
| Analog inputs | 2 x TI ADS1115-Q1 | Eight inputs, listed below |
| Panel power | TI TPS2553-Q1 | Limits the screen and buzzer to about 0.35A |
| ESD protection | TI ESD2CAN24-Q1, TVS2200, SMBJ13A | At every external connector |

"-Q1" parts are automotive grade (AEC-Q100 or AEC-Q101). The 15V request chip, TVS2200, thermocouple amplifier and ESP32 board are not.

## Connectors

| Connector | Type |
| --- | --- |
| Power | USB-C receptacle |
| Damper | RJ45 without magnetics, marked "DAMPER - NOT ETHERNET" |
| Thermocouple pit probe | Miniature type K socket, PCC-SMP style as on the v4.3 |
| Thermistor pit probe, food 1, 2 and 3 | 2.5mm mono jacks, Same Sky (CUI) MJ1-2503A as on the v4.3.5 |
| Screen, buttons and buzzer | Pin headers to the front panel |

### RJ45

| Pin | Old dampers | New dampers |
| --- | --- | --- |
| 1 | Unused | 4-wire fan speed control, off in version 1 |
| 2 | Unused | Unused |
| 3 | Servo +5V | Same |
| 4 | Ground, shared | Blower ground |
| 5 | Blower + | Same, 5 to 12V |
| 6 | Servo signal, 5V | Same |
| 7 | Unused | Blower speed signal (tach) |
| 8 | Unused | Servo ground |

**Two reserve links, not fitted.** They are bare pads for a later cable revision and change nothing until someone solders a 0 ohm resistor on.

| Link | If fitted | Gives up |
| --- | --- | --- |
| R201 | Pin 2 also carries blower +, so two contacts share the current. It comes after the blower fuse, so the current reading and limit still cover it | Pin 2 as a spare |
| R202 | Pin 1 becomes another ground | 4-wire fan speed control |

**Never fit them with an RDTC damper.** Those wire food probes to pins 1 and 2 and a thermocouple signal to pin 7, so R201 would put blower voltage on a probe. The damper cable needs matching wires, and the blower fuse limit (R34) stays at 1.8A until it is changed too.

## Analog inputs

| Converter | Input | Measures |
| --- | --- | --- |
| 0x48 | A0 | Pit thermistor |
| 0x48 | A1, A2 | Food 1, food 2 |
| 0x48 | A3 | 3.3V supply |
| 0x49 | A0 | Food 3 |
| 0x49 | A1 | Thermocouple amplifier |
| 0x49 | A2 | RJ45 pin 5 voltage, divided |
| 0x49 | A3 | Blower plus servo current, from both eFuses. This is the current in RJ45 pin 4 on old dampers |

The first converter matches the breadboard wiring, so the firmware there carries over.

## ESP32 pins

| GPIO | Use |
| --- | --- |
| 1 | 15V rail voltage, divided to stay under 2.9V even at 20V |
| 2, 47 | Screen I2C data, clock |
| 4, 5, 6, 7 | Buttons: Left, Right, Up, Down |
| 8, 9 | Probe I2C data, clock |
| 10 | Buzzer |
| 11 | Servo signal, through a 5V buffer |
| 12 | Blower voltage (PWM) |
| 13 | Blower enable, held off by a pull-down resistor |
| 14 | Watchdog heartbeat |
| 15 | Tach |
| 16 | 4-wire fan speed control |
| 17 | Blower fault from the eFuse |
| 18 | Servo power fault |
| 21 | Servo power enable, held off by a pull-down resistor |
| 41 | Screen power fault, low when the screen cable is shorted |
| 42 | Screen power enable, held on by a pull-up resistor |
| 19, 20 | USB data |

Left alone: 0, 3, 45 and 46 (startup settings), 35 to 37 (used by the memory), 38 and 48 (status light on different board versions), 43 and 44 (serial port).

## Blower supply (calculated)

The converter holds its feedback pin at 1.0V. Three 0.1% resistors set the output: 10k from output to feedback, 1.18k from feedback to ground, and 4.42k in total from feedback to the PWM pin, including the filter resistor.

| PWM signal | Blower voltage |
| --- | --- |
| 0V | 11.7V |
| 3.3V | 4.3V |

With part tolerances, the highest voltage firmware can ask for is about 12.0V. The eFuse trips between about 12.4V and 13.0V. If the converter fails, pin 5 peaks at about 13.3V before the eFuse opens, under the 13.5V limit (simulated). The firmware measures the real voltage and corrects it.

After a trip, the eFuse may not reconnect until the voltage falls to about 11.5V, so the firmware must lower it before retrying.

## Keeping the blower off

A stopped or restarting ESP32 can leave the blower voltage high, so voltage control alone isn't safe.

- Each heartbeat (GPIO 14) sets a flip-flop. The blower runs only while the flip-flop and the enable signal (GPIO 13) are both on. The servo works the same way with GPIO 21.
- If heartbeats stop, the watchdog clears the flip-flop within 0.25 seconds. It stays cleared until heartbeats return.
- The watchdog holds the flip-flop cleared at power-up, and pull-down resistors hold every enable off.
- The servo is included because a cable short between pins 3 and 5 would otherwise feed the blower from the servo's 5V.

This isn't a fire safeguard. A fire can keep burning on natural draft with the blower off.

## Thermocouple input

The v4.3 connects the negative wire to ground through 1k. That is too low for a probe whose tip touches its metal sheath, because small voltages between the grill and the board would shift the reading by many degrees. This board uses 1M, which Analog Devices recommends when the tip type isn't known. An unplugged probe still reads far too high, so the firmware can reject it. The amplifier runs from 3.3V so that it can't overdrive the converter.

## Rain and ESD

The aim is that the unit survives occasional rain without a sealed case. It isn't waterproof.

- **Case:** hood over the jacks, jacks facing sideways or down, drain hole at the lowest point, board raised off the floor, and a loop in each cable below its jack.
- **Coating:** conformal coating everywhere except the connectors, buttons and ESP32 board.
- **Shorts:** every RJ45 pin is designed to survive a steady short to the blower voltage or to ground.
- **ESD:** target of 8kV contact and 15kV air (IEC 61000-4-2).
- **Wet probe jacks give false readings.** They read too hot. An unplugged or broken probe with a wet jack can look like a real, cooler temperature.

## What the firmware must do

The breadboard firmware doesn't do these yet. **Don't connect a blower until it does.**

1. Send heartbeats from the control loop itself, at least every 0.15 seconds. Never use a timer or a PWM output for them. After a late heartbeat, turn both enables off before sending the next one, or the blower restarts at its old voltage.
2. Start and restart the blower at its lowest voltage. After an overvoltage trip the fuse may not reconnect until the voltage falls to about 11.5V.
3. After a blower fault, turn the enable off, set the lowest voltage, wait 2 seconds for the supply to fall, retry a few times, then stay off until the user restarts it. The fault signal is also low whenever the blower is disabled.
4. Stop the blower if the pit doesn't respond to full air, and warn that wet readings can't be trusted.
5. Turn the blower off if the 15V rail reads below 13V. Keep the servo off unless 15V is present, since a small USB source can't power it.
6. Don't move the servo while the blower runs at full power, and hold blower current to what a 15V 2A charger can supply.
7. If pin 5 shows voltage while the blower is off, turn the servo off too. That means the cable is shorted.
8. Read the second ADS1115 and move the screen to its own I2C bus.
9. Correct for the ADS1115's input resistance. Without that, a probe at 32°F reads about 2°F off (calculated).
10. Offer a one-point calibration for the thermocouple. The chosen parts alone can't guarantee ±2°F at 400°F.
11. Run the blower voltage PWM at 20kHz or more.
12. Read the cable current. Turn the servo off within 1 second if it passes 1.4A, or if the readings stop. If it still reads above 1.4A with the servo off, lower the blower until it doesn't, except for the short bursts in rule 13.
13. Hold the blower to 1.2A on average, and allow 1.5A only for short bursts. 1.5A is the RJ45's full rating near room temperature, so it is too much for long runs in a hot case.
14. Turn screen power off (GPIO 42 low) if its fault stays low for more than 0.1 seconds, and try again only every few minutes. Stop using the screen bus while it is off.

## Layout rules

1. Keep the thermocouple jack and amplifier at least 60mm from the converters, with no power current flowing under them.
2. Allow a board at least 100mm wide. The v4.3 is about 94mm.
3. Put the amplifier right at the thermocouple jack.
4. Hang the ESP32's antenna over the board edge, with no copper beneath it.
5. Bring blower ground and servo ground back to the power input separately.
6. Print each connector's function on the board.
7. Keep the ESP32 board's BOOT and RESET buttons reachable.
8. Use a 4-layer board. Give U3, U5, U6 and U11 wide copper with vias under their power pads. The schematic marks each spot with "LAYOUT, HEAT".
9. Leave air space over the ESP32 board's 3.3V regulator.

## Still open

- **ESP32 board heat.** Espressif has ended the 8MB board without PSRAM, which was rated to 85°C. The N16R8 that replaces it is rated to 65°C, or 85°C with an error-correction setting for its PSRAM. This firmware doesn't use PSRAM, so ask Espressif whether the 65°C limit still applies with PSRAM turned off. Measure the temperature inside the case.
- **RJ45 current.** Old dampers return blower and servo current through pin 4 alone. That can reach about 3A, against the jack's 1.5A rating, until the firmware turns the servo off.
- **Shielded cable.** If the damper end also joins the shield to ground, the shield carries blower current. Use unshielded cable, or join the shield at one end only.
- **Footprints:** the ones KiCad doesn't have are in `kicad/hm.pretty`, written by `kicad/tools/make_footprints.py`. Compare the probe jack and thermocouple socket with real parts on a 1:1 print, and check Q1's pin order against the Diodes drawing.
- **Hand soldering:** this version is nearly all surface mount. A through-hole version is being drawn.
- **Bench tests:** converter stability and temperature, plugging and unplugging chargers, each RJ45 short, ESD, grounded probes on several chargers, and the garden hose test.

## Changing the schematic

`kicad/tools/make_schematic.py` writes the KiCad files and the parts list. `kicad/tools/check.sh` rebuilds them, runs KiCad's rule check and compares every pin's connection with the intended one. It needs KiCad 9. Edits made in KiCad are overwritten if you run either script again.
