# Designing a case

A ready 3D printed case is in [esp32/case](../case/README.md). To design your own, use the sizes below.

**The board is a draft and hasn't been built.** Print a test plate with the holes, screen window and jack openings before a whole case.

Millimetres, **seen from the user's side with the screen at the top**. X runs right and Y runs up from the bottom left corner of the board. The [parts and heights list](part-heights.csv) gives the outline and height of every part, and the KiCad project exports a STEP model.

## Board

| Item | Size |
| --- | --- |
| Outline | 119.5 x 122.5, 1.6 thick |
| Mounting holes | 4 x 3.2 for M3 screws, each 4.3 from both edges of its corner. Keep screw heads and posts under 8 across |
| Antenna cutout | Bottom edge, X 46.5 to 73.5, 8.1 deep. The ESP32 board reaches about 5.5 into it, behind the main board. Keep metal, screws and wires at least 15 away |
| Front of the board | The screen's face is about 16.7 up*. Everything else is under 9 |
| Back of the board | The ESP32 board is 15.8 up, the RJ45 jack 15.5, and the large capacitors 14. Leave 18 |
| Whole stack | About 34 from the back of the ESP32 board to the screen's face*. With 2mm walls and air at the back, about 41 outside. 49.6 is the project's limit |

\* Depends on the screen. Measure yours.

## Front

| Part | Center | Size and height above the board |
| --- | --- | --- |
| Screen, DS1 | X 59.8, Y 99.0 | Circuit board 80 x 36. The visible area is about 64.5 x 16.4, centered near X 59.8, Y 99.1*. Face about 16.7 up |
| Left, SW1 | X 38.3, Y 45.0 | 12 x 12 button, tip at 7.3 |
| Right, SW2 | X 81.3, Y 45.0 | same |
| Up, SW3 | X 59.8, Y 62.0 | same |
| Down, SW4 | X 59.8, Y 28.0 | same |
| Power light, D3 | X 90.7, Y 68.0 | 3 across, about 8.4 high. It can stand taller, or use a light pipe |

- **Print loose caps for the buttons.** A cap has to bridge from the button's tip at 7.3 to the outside of the wall, so about 11 to 13 long. Give each a flange inside so it can't fall out, and use plastic, not metal.
- **Rain:** put a clear window over the screen and seal its edges. A thin flexible skin over the caps keeps drips out.

## Openings in the sides

"Behind" is the distance from the board's back face, away from the user, to the middle of the opening.

| Connector | Edge | Center along the edge | Behind | Body | Sticks out |
| --- | --- | --- | --- | --- | --- |
| USB-C power, J1 | Left | Y 22.0 | 1.7 | 9.0 wide, 3.4 high | 2.5 |
| Damper RJ45, J2 | Left | Y 44.4 | 7.8 | 16.5 wide, 15.5 high | 0.5 |
| Pit probe, J3 | Right | Y 17.0 | 5.5 | 7.0 wide, 9.5 high, 4 wide threaded neck | 3.8 |
| Food 1, J4 | Right | Y 30.0 | same | same | same |
| Food 2, J5 | Right | Y 43.0 | same | same | same |
| Food 3, J6 | Right | Y 56.0 | same | same | same |
| Thermocouple, J7 | Right | Y 84.0 | about 3.3* | 16.2 wide, about 6.5 high* | 3.9 |

\* Estimated. Measure the real part first.

- **The board can't drop straight into a one-piece box,** because jacks stick out on both sides. Split the case at the jacks, or make one side wall a loose panel.
- The probe jacks' necks are held by a nut on the outside, so the wall there should be about 1.4 thick.
- The ESP32 board's own USB plugs are inside, at about Y 73, pointing up toward the screen end, about 14 behind the board. Leave room for a plug, or a removable back cover, to load firmware by cable. The BOOT and RESET buttons are reached from the back.
- The contrast control RV1 is on the back at X 14.5, Y 114.5. Leave a small hole for a screwdriver, or set it before closing the case.
- The hottest parts, U3 and D6, are on the back near the left edge, at Y 60 to 78. Let warm air out behind and above them. The heat figures assume free air at 65°C at most, and the screen itself is rated to 70°C.

## Rain

Put a hood over the jacks, point them sideways or down, make a drain hole at the lowest point and lift the board off the floor. Print "DAMPER - NOT ETHERNET" beside J2.
