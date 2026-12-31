# Daughter board design (draft)

**Status: draft schematic and draft PCB layout. Nothing here has been built or tested, so don't order boards from it yet.** Calculated and simulated values are marked.

- [Schematic (PDF)](schematic.pdf)
- [KiCad 9 project](kicad/heatermeter-daughter.kicad_sch)
- [Parts list](kicad/bom.csv)
- [Checks and simulations](checks/README.md)
- [Measurements for case designers](CASE.md)

The ESP32-S3-DevKitC-1 plugs into this board. **It also fits backwards:** its USB plugs go at the end marked "USB END". The board holds the probe jacks, thermocouple socket, RJ45 jack, power supplies and safety cutoff.

## Partly assembled

The factory fits the small surface-mount parts. Builders solder everything else, and all of that is through-hole.

- **Factory:** the USB-C jack and its 15V request circuit, both power converters, the two probe converters, the three electronic fuses, the surge clamps and the small transistors, with the small parts next to them. The smallest is 0603 (1.6 x 0.8mm).
- **Builder:** the other connectors, the large capacitors, the logic chips and every other part. The "Soldered by" column of the [parts list](kicad/bom.csv) says which is which. It gives JLCPCB's part numbers for the factory's share, and the exact number to use at Digi-Key, Mouser or a US assembler.

The 2N3904's legs (Q2, Q4) are spread to a 2.54mm hole spacing. Buy the version with formed leads, or bend them gently.

Two ready-made parts remain: the ESP32 board and the thermocouple socket. An earlier all-surface-mount version is in the Git history at commit `4e1ca78`.

## Blocks

| Block | Part | Notes |
| --- | --- | --- |
| USB-C input | GCT USB4085 jack (J1), TI TPS25730D (U12) | Asks the charger for 15V and up to 3A. Four resistor pairs set this, so it needs no programming. The jack carries power only. Firmware loads through the ESP32 board's own USB port |
| Input protection | D1, D27, D28, F1 (5A), Q1 | Q1 turns on above about 10.6V, so a charger that only gives 5V or 9V never sees the large capacitors |
| Input noise filter | L3, 10µH | Keeps the converters' switching noise off the supply wires |
| 5V supply | TI TPS54331 (U1) | 5.2V before the fuse and diode, about 4.7V at the ESP32 board. Starts once the 15V rail passes about 7V |
| 5V electronic fuse | TI TPS259631 (U2) | Cuts off at about 6.3V, limits to 1.2A. D5 blocks power coming back from the ESP32 board |
| Blower supply | TI TPS54331 (U3) | 4.8 to 11.4V, 1.5A. Stops when the 15V rail falls below about 9V, so a weak charger can't take the ESP32 board down with it |
| Blower electronic fuse | TI TPS259631 (U4) | Cuts off at about 12.6V, limits to 1.7A. Retries by itself after a short, so the firmware must turn it off |
| Servo electronic fuse | TI TPS259631 (U7) | Limits to 1A, and retries like U4. D14 blocks 12V coming back from the cable |
| Watchdog | CD74HC123E, SN74HC08N | Turns the blower and servo off if the firmware stops |
| Thermocouple | Second ADS1115 (U10), RT1 | Read directly, without an amplifier. RT1 measures the socket's own temperature |
| Analog inputs | 2 x TI ADS1115 (U9, U10) | Eight inputs, listed below |
| Panel power | F2, 0.5A resettable fuse | Screen and buzzer |
| ESD protection | SMAJ16CA, SMF16CA, SMBJ13A, BAT85 | At every connector that leaves the case |

The AD8495 thermocouple amplifier of the v4.3 was dropped because every version was out of stock until at least February 2027.

## Parts and cost

- Mouser and Digi-Key stock was checked in late December 2026, partly from pages stored in October to December. We chose nothing that either marks as discontinued.
- The ESP32-S3-DevKitC-1-N16R8 was out of stock at Mouser until late February 2027. The N32R16V version fits the same sockets and pins, but needs its own firmware build.
- **Backup for the USB-C chip:** Infineon CYPD3177. Resistors set it to 15V without programming, and it was well stocked at Mouser, Digi-Key and LCSC. It isn't a drop-in part: it needs an external power switch and a new layout around the jack.
- The Omega thermocouple socket comes in packs of five. SparkFun sells single ones (PRT-13612).
- **Thin factory stock:** LCSC, JLCPCB's parts supplier, listed only a few hundred TPS25730D (Mouser and Digi-Key each had about 5,000), and its TVS2200 page read out of stock. Digi-Key had the TVS2200. JLCPCB can also order parts from outside distributors, which adds two to four weeks. Check all three before ordering.
- **About $110 each for five units, or $95 each for ten** (estimate, within about 15%). That covers every part on the board including the ESP32 board and thermocouple socket, the bare board, and JLCPCB's assembly fees and factory parts. It leaves out the front panel, case, charger, shipping, tax and duty.
- JLCPCB's assembly fee is mostly fixed, about $75 to $85 an order, so it falls from about $16 a unit at five to $9 at ten.
- Automotive grades are used where a stocked part cost about the same: the coils (L1 to L3), the builder's 1µF and 4.7µF ceramic capacitors, and F2 are AEC-Q200.

## Connectors

The jacks are chosen to take cable pulls through soldered legs or the case, not through their contacts.

| Connector | Type |
| --- | --- |
| Power | USB-C, GCT USB4085. All its contacts and its four shell legs are soldered through the board. The charger must offer 15V at 2A or more. One without 15V leaves the unit off. One with 15V below 2A may start it, but can shut off under load. There is no plain 12V input |
| Damper | RJ45 without magnetics, Amphenol RJHSE-5380, with two locating posts and two soldered shield legs. Marked "DAMPER" on the front and "NOT ETHERNET" on the back, so print that warning on the case too |
| Thermocouple pit probe | Miniature type K socket, PCC-SMP style as on the v4.3. Pads for an optional screw terminal |
| Thermistor pit probe, food 1, 2 and 3 | 2.5mm jacks, Same Sky MJ1-2502, with a threaded metal neck and nut. The nut clamps the jack to the case wall, which should be about 1.4mm thick there. The wall needs an open slot or a loose panel, so that the necks can enter |
| Screen, buttons and buzzer | 2 x 7 pin header to the front panel |

For the front panel's buttons, use sealed ones: E-Switch TL6300AF260QP (IP67, rated for 10 million presses) or Omron B3W-4055 (IP67, 1 million). They fit the same holes.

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

**Two reserve links, not fitted.** They are bare holes for a later cable revision and change nothing until someone solders a wire in.

| Link | If fitted | Gives up |
| --- | --- | --- |
| R201 | Pin 2 also carries blower +, so two contacts share the current. It comes after the blower fuse | Pin 2 as a spare |
| R202 | Pin 1 becomes another ground. Its track carries about 1A, so widen it first in a board meant for more | 4-wire fan speed control |

**Never fit them with an RDTC damper.** Those wire food probes to pins 1 and 2 and a thermocouple signal to pin 7, so R201 would put blower voltage on a probe. The damper cable needs matching wires, and the blower fuse limit (R22) stays at 1.7A until it is changed too.

## Analog inputs

| Converter | Input | Measures |
| --- | --- | --- |
| 0x48 | A0 | Pit thermistor |
| 0x48 | A1, A2 | Food 1, food 2 |
| 0x48 | A3 | 3.3V probe supply |
| 0x49 | A0, A1 | Thermocouple, as a pair, on the ±0.256V range |
| 0x49 | A2 | Food 3 |
| 0x49 | A3 | Total current coming back through the damper cable, 0.05V per amp |

The ESP32's own converter reads the 15V rail, blower voltage and thermocouple socket temperature.

## ESP32 pins

| GPIO | Use |
| --- | --- |
| 1 | 15V rail voltage, 15V reads 2.08V |
| 2 | RJ45 pin 5 voltage, divided by 4.9 |
| 4, 5, 6, 7 | Buttons: Left, Right, Up, Down |
| 8, 9 | Probe I2C data, clock |
| 10 | Thermocouple socket temperature |
| 11 | Servo signal, through a 5V buffer |
| 12 | Blower voltage (PWM) |
| 13 | Blower enable, held off by a pull-down resistor |
| 14 | Watchdog heartbeat |
| 15 | Tach |
| 16 | 4-wire fan speed control |
| 17 | Blower fault |
| 18 | Servo power fault |
| 21 | Servo power enable, held off by a pull-down resistor |
| 40 | Buzzer |
| 41, 42 | Screen I2C data, clock |

Left alone: 0, 3, 45 and 46 (startup settings), 35 to 37 (used by the memory), 38 and 48 (status light on different board versions), 47 (1.8V on the N32R16V), 19 and 20 (USB data), 43 and 44 (serial port).

## Blower supply (calculated)

The converter holds its feedback pin at 0.8V. Four 0.1% resistors set the output: 10k from output to feedback, 887 ohms from feedback to ground, and 4.98k in total from feedback to the PWM pin.

| PWM signal | Blower voltage |
| --- | --- |
| 0V | 11.4V, 11.9V at most with part tolerances |
| 3.3V | 4.8V |

The electronic fuse trips between 12.2V and 12.9V. The firmware measures the real voltage and corrects it.

## Keeping the blower off

A stopped or restarting ESP32 can leave the blower voltage high, so voltage control alone isn't safe.

- Each heartbeat (GPIO 14) restarts a 0.33 second timer. The blower runs only while the timer runs and its enable signal is on. The servo works the same way with its own enable.
- If heartbeats stop, the timer runs out and both turn off within 0.45 seconds.
- Pull-down resistors hold every enable off at power-up and during a reset.
- The servo is included because a cable short between pins 3 and 5 would otherwise feed the blower from the servo's 5V.

This isn't a fire safeguard. A fire can keep burning on natural draft with the blower off.

## Rain and ESD

The aim is that the unit survives occasional rain without a sealed case. It isn't waterproof.

- **Case:** hood over the jacks, jacks facing sideways or down, drain hole at the lowest point, board raised off the floor, and a loop in each cable below its jack.
- **Coating:** conformal coating everywhere except the connectors, buttons and ESP32 board.
- **Shorts:** every RJ45 pin is designed to survive a steady short to the blower voltage or to ground.
- **ESD:** target of 8kV contact and 15kV air (IEC 61000-4-2). The front panel wires have no clamps because they stay inside the case.
- **Wet probe jacks give false readings.** They read too hot. An unplugged or broken probe with a wet jack can look like a real, cooler temperature.

## What the firmware must do

The breadboard firmware doesn't do these yet. **Don't connect a blower until it does.**

1. Send heartbeats from the control loop itself, at least every 0.1 seconds. Never use a timer or a PWM output for them. After a late heartbeat, turn both enables off before sending the next one, or the blower restarts at its old voltage.
2. Start and restart the blower at its lowest voltage and ramp up. The fuse can overheat and cut out if the blower starts at full voltage.
3. Keep the blower setting at 11.2V or less. Above it, a sudden stop can trip the fuse.
4. After a blower or servo fault, turn that enable off at once, because the fuses retry by themselves about every 0.1 seconds. Catch both fault signals with an interrupt, since they clear between retries. Set the lowest blower voltage, wait 2 seconds, retry a few times, then stay off until the user restarts it. Keep an enable off for at least 0.1 seconds before turning it on again.
   The fault signals report overheating and overvoltage, not a current limit by itself. Treat a cable current near 1.6A, or pin 5 well below its setting, as an overload too.
5. Stop the blower if the pit doesn't respond to full air, and warn that wet readings can't be trusted.
6. Slow the blower if the 15V rail falls below 13V, which means the charger is too weak. The USB-C chip may cut the power at about 11.5V.
7. Don't move the servo while the blower runs at full power. A 30W charger could shut off.
8. If pin 5 shows voltage while the blower is off, turn the servo off too. That means the cable is shorted.
9. Read the cable current. Turn the servo off within 1 second if it passes 1.4A, or if the readings stop. If it still reads above 1.4A, lower the blower, except for the short bursts in rule 10.
10. Hold the blower to 1.2A on average, and allow 1.5A only for short bursts. 1.5A is the RJ45's full rating near room temperature.
11. Read the thermocouple and its socket temperature, and correct for the converter's input resistance (reads 0.62% low).
12. Offer a one-time thermocouple zero: short the socket, then store the offset. Without it the reading can be off by up to 4.6°C (8°F).
13. Run the blower voltage PWM at 20kHz or more, and move the screen to its own I2C bus.

## Layout rules

1. Keep the thermocouple socket and RT1 together, at least 60mm from the converters, with no power current flowing under them.
2. Keep U12, J1, D1 and C55 together at the board edge, with wide copper on the jack's power pins and U12's heat pads.
3. Put C16, C64 and D6 right at U3, and C7, C59 and D4 right at U1, each in a small loop with short wide copper. Give D4 and D6 a copper area on the front at their cathode pads, at least 0.7 square cm, and about eight holes to the ground layer at the other pad. Larger switching copper would cool a little better and radiate more. Keep the feedback and COMP parts close to the chip and away from the coil. Put D8 and C23 right at U4's output.
4. Cut the board away under the ESP32's antenna, and keep copper off every layer around the cutout.
5. Keep cable ground separate from board ground except at R200.
6. Give U2, U4 and U7 wide copper at their pins, and U1 and U3 copper and holes under their heat pads.
7. Print each connector's function on the board.
8. Keep the ESP32 board's BOOT and RESET buttons reachable, and nothing taller than 9mm where its two USB plugs go.
9. Bring each cable signal to its surge protection part first, and only then to the rest of the circuit.
10. Size every blower path for 2A.

## Board

119.5 x 122.5mm, four layers, 1.6mm thick, with a 27 x 8.1mm cutout at the ESP32's antenna.

| Layer | Copper assumed | Use |
| --- | --- | --- |
| Front | 1oz | Parts, signals, power areas |
| Inner 1 | 1oz | Ground, unbroken except for holes |
| Inner 2 | 1oz | Power areas and ground |
| Back | 1oz | Signals, power areas, ground |

The checks assume 0.21mm between the front and the ground layer, as in JLCPCB's standard four-layer build. **Choose 1oz inner copper when ordering.** The standard is 0.5oz, which costs less but leaves U3 almost no margin in the worst simulated case ([checks](checks/README.md#on-the-layout)).

## Still open

- **ESP32 board heat.** The N16R8's module is rated to 65°C air, or 85°C with an error-correction setting for its PSRAM. This firmware doesn't use PSRAM. Measure the temperature inside the case.
- **RJ45 current.** Old dampers return blower and servo current through pin 4 alone. That can pass the jack's 1.5A rating until the firmware turns the servo off.
- **Shielded cable.** If the damper end also joins the shield to ground, the shield carries blower current. Use unshielded cable, or join the shield at one end only.
- **Footprints:** compare the probe jack and thermocouple socket with real parts on a 1:1 print. `kicad/tools/make_footprints.py` writes the ones KiCad doesn't have.
- **Bench tests:** listed in [checks](checks/README.md#bench-only).

## Changing the schematic

`kicad/tools/make_schematic.py` writes the KiCad files and the parts list. `kicad/tools/check.sh` rebuilds them, runs KiCad's rule check and compares every pin's connection with the intended one. It needs KiCad 9. Edits made in KiCad are overwritten if you run either script again.
