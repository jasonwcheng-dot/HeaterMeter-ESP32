# 3D printed case for the HeaterMeter ESP32

**Not printed yet, for a board that hasn't been built yet.** Print the two fit tests first. The sizes of the screen, the RJ45 jack and the thermocouple socket come from datasheets, older cases and the board's 3D model, not from real parts.

![The case on its stand](case-front.png)

About 137.5 x 142.3 x 45.4mm with its rain hoods and buttons. Every part fits a 180 x 180mm bed, so a Prusa MK4 and any Bambu printer will do. Nothing needs supports.

- `f3d/`: Fusion 360 files with full history. Change sizes under Modify > Change Parameters (names start with `hm_`). Each file has its own copy of the parameters, so change a shared size in every part that uses it. `fit-test-front`, `button-cap-no-seal` and `window` aren't in here yet
- `step/`: for any other CAD program
- `3mf/` and `stl/`: turned the way they print
- `source/`: `spec.py` describes every part. `cqb.py` turns it into STEP files (needs CadQuery), `fusion_build.py` into Fusion 360 models, and `check.py` tests the parts against the [board's 3D model](../hardware/fabrication/heatermeter-one-board.step)
- [Tolerance stack](TOLERANCES.md)
- [Blower wiring, T568B](blower-wiring-T568B.pdf)

## Print

PETG, 0.4mm nozzle, 0.2mm layers, 4 walls, 30% infill. Keep the orientation of the files.

| Part | Print | Notes |
| --- | --- | --- |
| `fit-test-front`, `fit-test-jacks-and-nuts` | 1 each | **First**. The front test needs the built board |
| `front` | 1 | Face on the bed |
| `back-cover` | 1 | Back on the bed |
| `button-cap` and `button-seal-tpu` | 4 each | Seals in soft TPU |
| `button-cap-no-seal` | 4 | Instead of the two above if you can't print TPU. More rain gets in |
| `light-pipe` | 1 | Clear PETG, with a brim |
| `stand-leg` | 2 | Table stand |
| `wall-plate` | 1 | For magnets or wall screws, instead of the stand |
| `screen-frame` | 1 | Only if you leave the window out |

## Buy

| Item | Count | For |
| --- | --- | --- |
| M3 x 12 socket head screw | 8 | 4 hold the board, 4 hold the stand or wall plate |
| M3 x 16 socket head screw | 4 | Back cover |
| M3 hex nut | 8 | 4 for the cover, 4 for the stand or wall plate |
| 8mm stick-on rubber feet, at least 2mm tall | 4 | Needed: without them the stand slides when you press a button |
| Clear acrylic, 74 x 28 x 2mm | 1 | Window, optional |
| Magnets, 20 x 3mm discs | 4 | Magnet mount, optional |

## Use the fit tests

- **Front:** stand it on the front of the board on its four corner posts. The button tips, the power light and the screen's circuit board should come through freely, and the corner holes should line up.
- **Jacks:** the smooth side with the round recesses is the outside. Try each jack in its opening, and a USB-C plug in its recess.
- **Screws and nuts:** hold the plate with the thick block at the upper right. The small holes along its top edge are then 2.7, 2.8 and 2.9mm, left to right. Pick the one where an M3 screw bites firmly. The hex recesses below them are 5.4, 5.5 and 5.6mm, left to right. Pick the one that a nut needs a push to enter. The fourth holds a nut slid in from the side, as in the front. If yours differ, change `hm_m3_tap`, `hm_nut_press` or `hm_nut_slot`.

## Put it together

1. Glue the window into its recess from behind with clear silicone, all the way around. Or glue in the screen frame, or leave it empty. Only the window keeps rain off the screen.
2. Glue in the light pipe, wide end inside.
3. Slide four nuts into the slots beside the front's corner columns. Press four nuts into the back cover.
4. Drop in the button caps and stretch a seal over each tube.
5. Lower the board in, jacks into their notches. Fasten it with four M3 x 12. They cut their own thread, so drive them slowly and stop when snug.
6. Set the contrast (RV1), then close the cover with four M3 x 16. A small screwdriver also reaches RV1 through the hole in the back.
7. Put the nuts on the probe jacks, **finger tight**. Take them off before you open the cover again, because they clamp both halves.
8. Fasten the stand legs or the wall plate with four M3 x 12. The lower screw of each leg is reached through the hole in its sole, with a long 2.5mm hex key. Stick on the rubber feet.

## Mount it

- **Table:** the stand leans the case back 30 degrees.
- **Magnets:** glue them into the wall plate from the side that faces the case, all the same way up. They pull through 0.8mm of plastic. Ordinary neodymium magnets weaken above 80C.
- **Wall:** two screws 36mm apart, in the keyholes. Shank 4mm or less, head under 9mm wide and 4mm thick. Leave the heads standing about 5.5mm off the wall.
- The four nuts in the back are 75mm apart, the same spacing as small monitor arms (VESA 75, which normally uses M4 screws).
- **A large steel sheet behind the case can weaken the Wi-Fi.** Try it before you drill.
- Don't run it lying on its back. That covers the vents.
- **Keep it off the grill and its lid.** PETG softens at about 75C, and the board's own limit is 65C air.

## Rain

It should live through rain, but it isn't waterproof. The front overlaps the back cover at the top, hoods shade the jacks, the buttons have seals and water can drain at the bottom. The joint beside the jacks is a plain one, so a thin foam strip or silicone grease helps there. Use it upright, on its stand or on a wall.
