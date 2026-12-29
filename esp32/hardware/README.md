# Daughter board design (draft)

**Status: design proposal. No schematic or PCB exists yet, and nothing here has been built or tested.** Values marked "calculated" are starting points for the schematic.

The ESP32-S3-DevKitC-1 plugs into this board. The board holds the probe jacks, thermocouple amplifier, RJ45 jack, USB-C power and blower supply.

![Board floor plan](floorplan.png)

## Where the USB-C goes

**On the daughter board, next to the RJ45, at the opposite end from the probes.** The original v4.3 board puts its power jack beside the RJ45 and its probe jacks at the far end too.

- **It can't be the ESP32 board's own USB port.** The blower needs up to 12V, and that port only accepts 5V. The daughter board's USB-C asks the charger for 15V.
- **It must be far from the thermocouple jack.** The amplifier measures the temperature at its own end of the thermocouple. Heat from the power parts would shift the pit reading.
- **One port does both jobs.** Its data wires go to the ESP32's USB pins, so the same port can load firmware. The ESP32 board's own two ports stay inside the case.

## Blocks

| Block | Proposed part | Notes |
| --- | --- | --- |
| USB-C power | TI TPS25730A | Asks for 15V using resistors, no programming needed |
| 5V supply | TI LMR33630-Q1 | ESP32 board and servo. A load switch or ideal diode keeps this and the ESP32 board's USB port from feeding each other |
| Blower supply | TI LMR33630-Q1 | 5 to 12V, up to 1.5A, set by an ESP32 PWM signal. Hardware keeps it off below about 13V input, so it never runs from a 5V, 9V or 12V charger |
| Blower cutoff | TI TPS25940-Q1 eFuse | Cuts off at about 13V and limits current. Also reports blower current |
| Watchdog | TI TPS3431-Q1 plus a flip-flop with a clear input | Turns the blower off and keeps it off if the firmware stops |
| Servo power switch | A second TPS25940-Q1 | Limits servo current to about 1A. Survives 12V from the blower wire if the cable shorts |
| Thermocouple | Analog Devices AD8495**C**RMZ | Same amplifier family as the v4.3, and the original firmware already supports it. The C grade is needed for ±2°F |
| Analog inputs | 2 x TI ADS1115-Q1 | Eight inputs, listed below |

"-Q1" parts are automotive grade (AEC-Q100). The USB-C controller and thermocouple amplifier are not. Parts for the flip-flop, 5V servo buffer, fan speed output, tach input and surge protection still have to be chosen.

## Connectors

| Connector | Type |
| --- | --- |
| Power | USB-C receptacle |
| Damper | RJ45 without magnetics, marked "DAMPER - NOT ETHERNET" |
| Thermocouple pit probe | Miniature type K socket, PCC-SMP style as on the v4.3 |
| Thermistor pit probe, food 1, 2 and 3 | 2.5mm mono jacks, CUI MJ-2508 as on the v4.3 |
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

## Analog inputs

| Converter | Input | Measures |
| --- | --- | --- |
| 0x48 | A0 | Pit thermistor |
| 0x48 | A1, A2 | Food 1, food 2 |
| 0x48 | A3 | 3.3V supply |
| 0x49 | A0 | Food 3 |
| 0x49 | A1 | Thermocouple amplifier |
| 0x49 | A2 | Blower voltage, divided |
| 0x49 | A3 | Blower current, from the eFuse |

The first converter matches the breadboard wiring, so the firmware there carries over.

## ESP32 pins

| GPIO | Use |
| --- | --- |
| 1 | Input voltage, divided to stay under 3.3V even at 20V |
| 4, 5, 6, 7 | Buttons: Left, Right, Up, Down |
| 8, 9 | I2C data, clock |
| 10 | Buzzer |
| 11 | Servo signal, through a 5V buffer |
| 12 | Blower voltage (PWM) |
| 13 | Blower enable, held off by a pull-down resistor |
| 14 | Watchdog heartbeat |
| 15 | Tach |
| 16 | 4-wire fan speed control |
| 17 | Blower fault from the eFuse |
| 18 | Servo power fault |
| 19, 20 | USB data |

Left alone: 0, 3, 45 and 46 (startup settings), 35 to 37 (used by the memory), 38 and 48 (status light on different board versions), 43 and 44 (serial port).

## Blower supply (calculated)

The converter holds its feedback pin at 1.0V. Three 0.1% resistors set the output: 100k from output to feedback, 11.5k from feedback to ground, and 44.2k in total from feedback to the PWM pin, including the filter resistor.

| PWM signal | Blower voltage |
| --- | --- |
| 0V | 12.0V |
| 3.3V | 4.5V |

With part tolerances, the highest voltage firmware can ask for is about 12.2V. The eFuse trips between about 12.7V and 13.3V, so it stays under the 13.5V limit without tripping in normal use. The firmware measures the real voltage and corrects it.

After a trip, the eFuse may not reconnect until the voltage falls to about 11.8V, so the firmware must lower it before retrying.

## Keeping the blower off

A stopped or restarting ESP32 can leave the blower voltage high, so voltage control alone isn't safe. The watchdog chip only pulses its output, which isn't enough either: the blower would come back on between pulses.

A flip-flop fixes that. The eFuse is enabled only while the flip-flop output and the enable signal are both on.

- Each heartbeat (GPIO 14) copies the enable signal (GPIO 13) into the flip-flop.
- If the heartbeats stop, the watchdog clears it within about 2 seconds.
- With no heartbeat, nothing can turn it back on.
- Turning the enable signal off stops the blower at once.
- A power-up circuit clears the flip-flop, and pull-down resistors hold GPIO 13, GPIO 14 and the eFuse enable off.

The temperature control loop has to send the heartbeat itself, so that a stuck loop stops it.

## Thermocouple input

The v4.3 connects the negative wire to ground through 1k. That is too low for a probe whose tip touches its metal sheath, because small voltages between the grill and the board would shift the reading by many degrees. This board uses 1M, which Analog Devices recommends when the tip type isn't known. An unplugged probe still reads far too high, so the firmware can reject it. The amplifier runs from 3.3V so that it can't overdrive the converter.

## Layout rules

1. Keep the thermocouple jack and amplifier at least 60mm from the converters, with no power current flowing under them.
2. Allow a board at least 100mm wide. The v4.3 is about 94mm.
3. Put the amplifier right at the thermocouple jack.
4. Hang the ESP32's antenna over the board edge, with no copper beneath it.
5. Bring blower ground and servo ground back to the power input separately.
6. Print each connector's function on the board.
7. Keep the ESP32 board's BOOT and RESET buttons reachable.

## To settle in the schematic

- **Plain 5V sources.** TI says the TPS25730A passes 5V through from a 5V charger that speaks USB PD. It isn't clear that it does for an ordinary computer port or old charger. That decides whether firmware can be loaded through this port from any computer, so it needs an answer from TI or a test on their evaluation board.
- **Shorted damper cable.** The blower wire carries up to 13.3V. Pins 1, 6 and 7 must survive that continuously, as pin 3 does.
- **Charger size.** Full load is about 28W (estimated), so the board needs a 15V charger rated for at least 2A. Decide how firmware limits the blower on a smaller 15V charger.
- **Grounded probes.** Test one on a grounded metal grill with several chargers, since charger leakage could shift the reading.
- **Fast blower cutoff.** Test that the voltage can't overshoot in the moment before the eFuse trips.
- **Current reading.** Size the eFuse's current output so it can't exceed 3.3V.
- **ESP32 board's USB port.** It shares the same data pins, so cover it once this port is in use.
- Socket spacing for the exact ESP32 board, taken from Espressif's drawing.
- Protection parts for the USB-C, RJ45 and probe connectors.
