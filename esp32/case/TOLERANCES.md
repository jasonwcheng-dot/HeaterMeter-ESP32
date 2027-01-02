# Tolerance stack

**Likely case: every gap stays open. Absolute worst case: 13 gaps could close by 0.04 to 0.22mm.** That needs every tolerance to be at its limit in the same direction. The answer then is usually a few strokes with a file.

- **Likely** is the root of the summed squares, about 3 sigma. Each gap then holds in 997 of 1,000 cases, if the tolerances are right.
- **Worst case** adds every tolerance up.
- **Assumed, not measured:** a printed feature sits within 0.2mm, the case is within 0.3mm across, heights within 0.15mm, and soldered parts within 0.15mm. The screen's height is only known to about 0.5mm, and the thermocouple socket's to 0.3mm.
- The case is taken as 40C warmer than when it was printed. PETG grows more than the board does.

All in millimetres.

| Gap | As drawn | Worst case | Likely (3 sigma) | Left at worst | Left, likely | If it closes |
|---|---|---|---|---|---|---|
| Board edge to side wall | 0.60 | ±0.73 | ±0.31 | -0.13 | +0.29 | board rubs the wall, file it |
| Probe jack neck in its hole, up and down | 0.60 | ±0.73 | ±0.31 | -0.13 | +0.29 | neck touches the hole |
| Probe jack neck in its hole, front to back | 0.60 | ±0.76 | ±0.35 | -0.16 | +0.25 | neck touches, cover stays open |
| RJ45 jack, each side | 0.65 | ±0.83 | ±0.33 | -0.18 | +0.32 | file the opening |
| RJ45 jack, behind | 0.80 | ±0.86 | ±0.39 | -0.06 | +0.41 | cover stays open |
| USB-C jack, each side | 0.60 | ±0.68 | ±0.29 | -0.08 | +0.31 | file the opening |
| USB-C jack to the tongue behind it | 0.66 | ±0.66 | ±0.33 | +0.00 | +0.33 | cover stays open |
| USB-C plug body (12.35 wide at most) in its recess | 0.62 | ±0.68 | ±0.29 | -0.06 | +0.33 | plug stops short |
| Thermocouple socket, each side | 0.65 | ±0.73 | ±0.31 | -0.08 | +0.34 | file the opening |
| Thermocouple socket, behind (socket height is an estimate) | 0.80 | ±0.96 | ±0.45 | -0.16 | +0.35 | cover stays open |
| Button: free play, switch to seal to cap to wall | 1.11 | ±0.80 | ±0.37 | +0.31 | +0.74 | button held down |
| Button cap in its hole, per side | 0.30 | ±0.20 | ±0.14 | +0.10 | +0.16 | cap sticks |
| Button cap still proud at the click | 1.14 | ±0.90 | ±0.38 | +0.24 | +0.76 | finger bottoms out first |
| Screen to window (screen height is an estimate) | 1.51 | ±1.26 | ±0.61 | +0.25 | +0.90 | window lifts off its glue |
| Screen to no-window frame (estimate) | 1.10 | ±1.06 | ±0.58 | +0.04 | +0.52 | sand the frame |
| Screen opening beyond the visible area, each side | 1.00 | ±0.88 | ±0.41 | +0.12 | +0.59 | edge of the picture hidden |
| Overlap of the two halves | 0.25 | ±0.30 | ±0.17 | -0.05 | +0.08 | tight, sand it |
| Cover screw past its nut (M3 x 16) | 1.60 | ±0.68 | ±0.42 | +0.92 | +1.18 | nut not fully threaded |
| Stand and wall plate screws past their nuts (M3 x 12) | 1.60 | ±0.78 | ±0.48 | +0.82 | +1.12 | nut not fully threaded |
| Board screw to the bottom of its hole (M3 x 12) | 2.60 | ±0.71 | ±0.43 | +1.89 | +2.17 | screw bottoms out |
| Back nut pads to the nearest part | 1.21 | ±0.96 | ±0.45 | +0.25 | +0.76 | pad presses on a part |
| ESP32 board to the back wall | 2.20 | ±0.96 | ±0.45 | +1.24 | +1.75 | back presses on the ESP32 board |
| USB-C jack face outside the floor of its recess | 0.71 | ±0.75 | ±0.32 | -0.04 | +0.39 | plug stops short |
| Nut in its slot, total | 0.20 | ±0.15 | ±0.15 | +0.05 | +0.05 | press harder, or open the slot |
| Cover screws through both halves | 0.40 | ±0.45 | ±0.32 | -0.05 | +0.08 | screw rubs |
| Stand and wall plate holes, over 75mm | 0.40 | ±0.40 | ±0.28 | +0.00 | +0.12 | screw rubs |
| Probe jack thread left for its nut | 0.81 | ±1.03 | ±0.39 | -0.22 | +0.42 | less than 1mm of thread |

## What it changed

- The openings for the jacks grew by 0.2 to 0.3mm per side.
- The front wall moved 0.3mm away from the screen.
- The wall plate's screws sit deeper, so they pass right through their nuts.
- The USB-C recess is 0.7mm shallower, so a plug's body can't stop on the case before the plug is fully in.

## Watch these

1. **Probe jacks.** The neck is taken as 4mm wide. If the real one is nearer 5mm, the 5.2mm holes are too tight.
2. **Thread for the jack nuts.** Likely 1.4mm or more, at worst 0.8mm. Use thin nuts.
3. **Overlap between the halves.** Only 0.08mm is left in the likely case. Sand it if it's tight.
4. **The screen.** Measure a real one before you glue the window in.

Source: [tolstack.py](source/tolstack.py).
