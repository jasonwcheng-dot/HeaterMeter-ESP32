# HeaterMeter ESP32 board (draft)

**Status: draft schematic and draft PCB layout. Nothing here has been built or tested, so don't order boards from it yet.** Calculated and simulated values are marked.

- [Schematic (PDF)](schematic.pdf)
- [KiCad 9 project](kicad/heatermeter-daughter.kicad_sch)
- [Parts list](kicad/bom.csv)
- [Checks and simulations](checks/README.md)
- [Measurements for case designers](CASE.md)
- [Files for ordering, 3D model and pictures](fabrication/README.md)

The ESP32-S3-DevKitC-1 plugs into this board. **It also fits backwards:** its USB plugs go at the end marked "USB END". Everything is on this one board: probe jacks, thermocouple socket, RJ45 jack, power supplies, safety cutoff, screen, buttons and buzzer. The screen, the four buttons and the power light are on the front, facing the user. Every other part is on the back.

The KiCad files are still called "heatermeter-daughter", from when the screen and buttons were on a second board.

## Partly assembled

The factory fits 214 parts, nearly all surface-mount and all on the back. The builder solders the last 28, which are all through-hole.

- **Factory:** the USB-C jack and every chip, resistor, small capacitor, diode, transistor and coil. The smallest is 0603 (1.6 x 0.8mm).
- **Builder:** the ESP32 sockets, the other jacks, the large capacitors, the fuse clips, RT1, the power light, the buzzer, the contrast control, the buttons and the screen.

The "Soldered by" column of the [parts list](kicad/bom.csv) says which is which. It gives JLCPCB's part numbers for the factory's share, and the number to use at Digi-Key, Mouser or a US assembler.

### Soldering order

The screen covers the joints of C6, C8, C9, C19 and the buzzer, so it goes on last.

1. **Buttons,** on the front. Their joints are on the back, and those of SW3 and SW4 end up between the two sockets.
2. **Sockets for the ESP32 board.** Plug the board into them while you solder, so that they stay straight, then take it out.
3. **Power light (D3),** on the front, before C41 on the back.
4. **Everything else on the back,** low parts first. Each large capacitor's "+" is printed on the board.
5. **Trim the legs to 2mm or less where the screen will sit,** and to 3mm elsewhere. The buzzer's are about 13mm long.
6. **Check it without the screen.** Look for solder bridges. Leave the fuse out of its clips, the USB-C jack unplugged and the ESP32 board out. Feed 15V, limited to about 1A, into TP1 (+) and TP7 (ground). Check 15V at TP2 and 4.9 to 5.2V at TP6. Then switch off, plug the ESP32 board in, switch on and check about 4.7V at TP6 and 3.3V at TP4. Switch off, disconnect the supply, fit the fuse and test with a USB-C charger.
7. **Screen,** on four 6mm nylon standoffs with M2 screws. Put its 16-pin header in first and solder it last. RV1, on the back, sets the contrast.

Two earlier versions are in the Git history: all surface-mount at `4e1ca78`, and mostly through-hole with a separate front panel at `ea1623a`.

## Blocks

| Block | Part | Notes |
| --- | --- | --- |
| USB-C input | GCT USB4085 jack (J1), TI TPS25730D (U12) | Asks the charger for 15V and up to 3A. Four resistor pairs set this, so it needs no programming. The jack carries power only. Firmware loads through the ESP32 board's own USB port |
| Input protection | D1, D27, D28, F1 (5A), Q1 | Q1 turns on above about 10.6V, so a charger that only gives 5V or 9V never sees the large capacitors |
| Input noise filter | L3, 10µH | Keeps the converters' switching noise off the supply wires |
| 5V supply | TI TPS54331 (U1) | 5.2V before the fuse and diode, about 4.7V at the ESP32 board. Starts once the 15V rail passes about 7V |
| 5V electronic fuse | TI TPS259631 (U2) | Cuts off at about 6.3V, limits to 1.2A. D5 blocks power coming back from the ESP32 board |
| Blower supply | TI TPS54331 (U3) | 4.8 to 11.5V, 1.5A. Stops when the 15V rail falls below about 9V, so a weak charger can't take the ESP32 board down with it |
| Blower electronic fuse | TI TPS259631 (U4) | Cuts off at about 12.6V, limits to 1.7A. Retries by itself after a short, so the firmware must turn it off |
| Servo electronic fuse | TI TPS259631 (U7) | Limits to 1A, and retries like U4. D14 blocks 12V coming back from the cable |
| Watchdog | CD74HC123M, 74HC08D | Turns the blower and servo off if the firmware stops |
| Thermocouple | Second ADS1115 (U10), RT1 | Read directly, without an amplifier. RT1 measures the socket's own temperature |
| Analog inputs | 2 x TI ADS1115 (U9, U10) | Eight inputs, listed below |
| Screen | Newhaven NHD-0216K1Z, 16 x 2 characters (DS1), PCF8574 (U13) | 5V, on its own I2C bus at address 0x27. The common 80 x 36mm screens have the same size and pins |
| Screen power | F2, 0.5A resettable fuse | 4.7 to 5.5V at the screen. It is taken before D5, because after D5 the voltage could be too low for the screen |
| ESD protection | SMAJ16CA, SMF16CA, SMBJ13A, BAT43W | At every connector that leaves the case |

The AD8495 thermocouple amplifier of the v4.3 was dropped because every version was out of stock until at least February 2027.

## Parts and cost

- **Before ordering boards, do the [1:1 paper check](fabrication/paper-check-print.pdf).** Buy one of each jack, the screen, a button and the other through-hole parts (about $35 plus shipping, and the ESP32 board if you have one), print it at 100% and press the real parts onto it. A wrong hole would ruin the whole batch.
- Stock was checked on 2 January 2027 at LCSC (JLCPCB's parts supplier), Mouser and Digi-Key. Some LCSC pages were copies from October to December. We chose nothing that the sellers mark as discontinued. Everything was well stocked except the three parts below. Ordinary resistors, capacitors and small transistors weren't looked up one by one.
- **TPS25730D, the USB-C chip (U12):** LCSC had only 45, down from about 530 in late December. Mouser had 6,597 and Digi-Key 5,667.
- **TVS2200DRVR, the USB-C surge clamp (D1):** none at LCSC or Mouser, 150 at Digi-Key. JLCPCB can order both chips from outside distributors before assembly ("global sourcing"), which adds two to four weeks. LCSC stocks a TVS2200DRVR(ES) by ElecSuper (C49383415). We haven't compared its data with the original, so don't swap it in.
- **ESP32-S3-DevKitC-1-N16R8:** none at Mouser (94-day lead time), and not listed at Digi-Key. It plugs in, so it doesn't hold up the boards. The N32R16V fits the same sockets and pins, but needs its own firmware build. Many sellers offer copies under the same name. Check that the two pin rows are 22.86mm apart with 22 pins each, and lay it on the paper print first.
- **Backup for the USB-C chip:** Infineon CYPD3177. Resistors set it to 15V without programming, and it was well stocked at Mouser, Digi-Key and LCSC in December 2026. It isn't a drop-in part: it needs an external power switch and a new layout around the jack.
- The Omega thermocouple socket comes in packs of five. SparkFun sells single ones (PRT-13612).
- **About $135 each for five units, or $110 each for ten** (a rough estimate, not a quote). That covers the electronic parts including the screen, buttons and ESP32 board, the bare board, and JLCPCB's assembly fees. It leaves out the case, screws and standoffs, charger, shipping, tax and duty. LCSC pages gave volume prices, so the small-order prices are estimated from those. The bare board price is a guess.
- That assumes JLCPCB's Economic assembly: one side, four layers, 1.6mm thick, 50 boards at most, "standard stack-up only". **We couldn't confirm that it accepts this board's 1oz inner copper.** If it doesn't, Standard assembly makes it about $150 or $115. Don't drop to 0.5oz inner copper to save that, because the blower converter needs it for cooling.
- JLCPCB's assembly fee is mostly fixed, about $135 to $150 an order. Most of that is $3.07 for each of the 34 part types that it doesn't keep loaded on its machines.
- Automotive grades are used where a stocked part cost about the same. The coils (L1 to L3) are AEC-Q200.

## Connectors

The jacks are chosen to take cable pulls through soldered legs or the case, not through their contacts.

| Connector | Type |
| --- | --- |
| Power | USB-C, GCT USB4085. All its contacts and its four shell legs are soldered through the board. The charger must offer 15V at 2A or more. One without 15V leaves the unit off. One with 15V below 2A may start it, but can shut off under load. There is no plain 12V input |
| Damper | RJ45 without magnetics, Amphenol RJHSE-5380, with two locating posts and two soldered shield legs. Marked as a damper port and "NOT ETHERNET" on both sides of the board. Print that on the case too |
| Thermocouple pit probe | Miniature type K socket, PCC-SMP style as on the v4.3. Pads for an optional screw terminal |
| Thermistor pit probe, food 1, 2 and 3 | 2.5mm jacks, Same Sky MJ1-2502, with a threaded metal neck and nut. The nut clamps the jack to the case wall, which should be about 1.4mm thick there. The wall needs an open slot or a loose panel, so that the necks can enter |

The buttons are sealed E-Switch TL6300AF260QP (IP67, rated for 10 million presses). Two plastic pegs under each one take the sideways push.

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

**One reserve link, R201, not fitted.** It is an empty pair of 1206 pads for a later cable revision and changes nothing until someone solders a link across. Use a 0 ohm link rated for 2A or a short wire.

With R201 fitted, pin 2 also carries blower +, so two contacts share the current. It comes after the blower fuse. The cable must then use pins 2 and 5 for power and join pins 4 and 8 at the damper for ground. With a 2A blower, pins 4 and 8 carry about 1A each. A stalled servo raises that to about 1.5A, the jack's limit, so the firmware must still switch the servo off. The blower fuse limit (R22) stays at 1.7A until it is changed too, and the current limits in the firmware rules assume one power pin, so they need new values as well.

**Never fit R201 with an RDTC damper.** Those wire food probes to pins 1 and 2 and a thermocouple signal to pin 7, so R201 would put blower voltage on a probe.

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

The converter holds its feedback pin at 0.8V. Four 0.1% resistors and one 1% resistor set the output: 10k from output to feedback, 1k (with 7.5k across it, 882 ohms together) from feedback to ground, and 4.98k in total from feedback to the PWM pin.

| PWM signal | Blower voltage |
| --- | --- |
| 0V | 11.5V, 11.9V at most with part tolerances |
| 3.3V | 4.8V |

The electronic fuse trips between 12.2V and 12.9V. The firmware measures the real voltage to check it, and leaves the regulating to the converter.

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
- **ESD:** target of 8kV contact and 15kV air (IEC 61000-4-2). The buttons and screen have no clamps of their own. The case must keep fingers off their pins, so use plastic button caps.
- **Wet probe jacks give false readings.** They read too hot. An unplugged or broken probe with a wet jack can look like a real, cooler temperature.

## What the firmware must do

The firmware in this repository follows these rules. They have only been tested in simulation, so follow [the bench tests](../SAFETY.md#tests-on-a-real-board) before connecting a blower near a fire.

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
13. Run the blower voltage PWM at 20kHz or more, and move the screen to its own I2C bus (GPIO 41 and 42, address 0x27), the buzzer to GPIO 40.

## Layout rules

1. Keep the thermocouple socket and RT1 together, at least 45mm from the converters' coils and chips, with no power current flowing under them.
2. Keep U12, J1, D1 and C55 together at the board edge, with wide copper on the jack's power pins and U12's heat pads.
3. Put C16, C64 and D6 right at U3, and C7, C59 and D4 right at U1, each in a small loop with short wide copper. Give D4 and D6 a copper area on their own side at their cathode pads, at least 0.7 square cm, and about eight holes to the ground layer at the other pad. Larger switching copper would cool a little better and radiate more. Keep the feedback and COMP parts close to the chip and away from the coil. Put D8 and C23 right at U4's output.
4. Cut the board away under the ESP32's antenna, and keep copper off every layer around the cutout, about 8mm to each side at the board's edge.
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
| Back of the unit (KiCad F.Cu) | 1oz | Factory parts, signals, power areas |
| Inner 1 | 1oz | Ground, unbroken except for holes |
| Inner 2 | 1oz | Power areas and ground |
| Front of the unit (KiCad B.Cu) | 1oz | Screen, buttons, signals, power areas, ground |

The checks assume 0.21mm between the parts side and the ground layer, as in JLCPCB's standard four-layer build. **Choose 1oz inner copper when ordering.** The standard is 0.5oz, which costs less but leaves U3 much less margin in the worst simulated case ([checks](checks/README.md#on-the-layout)).

## Still open

- **ESP32 board heat.** The N16R8's module is rated to 65°C air, or 85°C with an error-correction setting for its PSRAM. This firmware doesn't use PSRAM. Measure the temperature inside the case.
- **Screen heat.** The screen is rated to 70°C, and the 5V supply sits behind it. Measure its temperature in the closed case.
- **Antenna.** Its range next to this board's copper has not been measured.
- **RJ45 current.** Old dampers return blower and servo current through pin 4 alone. That can pass the jack's 1.5A rating until the firmware turns the servo off.
- **Shielded cable.** If the damper end also joins the shield to ground, the shield carries blower current. Use unshielded cable, or join the shield at one end only.
- **Footprints:** compare the probe jack, thermocouple socket, screen and buttons with real parts on a 1:1 print. `kicad/tools/make_footprints.py` writes the ones KiCad doesn't have.
- **Bench tests:** listed in [checks](checks/README.md#bench-only).

## Changing the schematic

`kicad/tools/make_schematic.py` writes the KiCad files and the parts list. `kicad/tools/check.sh` rebuilds them, runs KiCad's rule check and compares every pin's connection with the intended one. It needs KiCad 9. Edits made in KiCad are overwritten if you run either script again.
