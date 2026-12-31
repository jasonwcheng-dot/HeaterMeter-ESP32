# Designing a case

**The board is a draft and hasn't been built.** Print a test plate with the holes and jack openings before a whole case.

Millimetres, seen from the front (parts) side. X runs right and Y runs up from the bottom left corner. The [parts and heights list](part-heights.csv) gives the outline and height of every part, and the KiCad project exports a STEP model.

## Board

| Item | Size |
| --- | --- |
| Outline | 119.5 x 122.5, 1.6 thick |
| Mounting holes | 4 x 3.2 for M3 screws, each 4.3 from both edges of its corner. Keep screw heads and posts under 8 across |
| Antenna cutout | Top edge, X 56.2 to 83.2, 8.1 deep. The ESP32 board reaches about 5.5 into it. Keep metal, screws and wires at least 15 away |
| Tallest part | Q1, 18.8 above the board. Leave 21 |
| Below the board | Leave 4 for trimmed legs and solder |

## Openings

"Height" is measured up from the board's top face.

| Connector | Edge | Center along the edge | Body | Sticks out |
| --- | --- | --- | --- | --- |
| USB-C power, J1 | Left | Y 100.5 | 9.0 wide, 3.4 high | 2.5 |
| Damper RJ45, J2 | Left | Y 78.1 | 16.5 wide, 15.5 high | 0.5 |
| Pit probe, J3 | Right | Y 105.5 | 7.0 wide, about 6 high*, 4 wide threaded neck about 3 up* | 3.8 |
| Food 1, J4 | Right | Y 92.5 | same | same |
| Food 2, J5 | Right | Y 79.5 | same | same |
| Food 3, J6 | Right | Y 66.5 | same | same |
| Thermocouple, J7 | Right | Y 38.5 | 16.2 wide, about 6.5 high* | 3.9 |
| Screen and buttons, J8 | None, inside | X 86.3, Y 102.6 | Ribbon cable plug on top, about 8.5 high before the plug | |

\* Estimated. Measure the real part first.

- The probe jacks' necks are held by a nut on the outside, so the wall there should be about 1.4 thick, with an open slot or loose panel so the necks can go in.
- The ESP32 board's own USB plugs face the bottom edge, at about Y 49. Their centers are about 14 above the board. Leave room for a plug if you want to load firmware without opening the case, and for a finger on its BOOT and RESET buttons.
- Let warm air out above the lower left quarter. The hottest parts, U3 and D6, are there, and the heat figures assume free air at 65°C at most.

## Rain

Put a hood over the jacks, point them sideways or down, make a drain hole at the lowest point and lift the board off the floor. Print "DAMPER - NOT ETHERNET" beside J2.
