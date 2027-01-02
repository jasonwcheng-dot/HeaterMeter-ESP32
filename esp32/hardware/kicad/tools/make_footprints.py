#!/usr/bin/env python3
"""Writes hm.pretty: the footprints KiCad's own library doesn't have. Run: python3 make_footprints.py
Sources, all in mm:
 MJ1-2502: the recommended layout in Same Sky's datasheet, 2024-09-12.
 SRP1038A: the recommended layout in Bourns' datasheet.
 PCC-SMP: Bryan Mayland's HeaterMeter v4.3.5 library (eagle/Base/HeaterMeterPI.pretty), compared with Digi-Key's. Holes are round 1.78 as in Omega's drawing (4 x 1.77); the v4.3.5 had 1.0 x 1.7 slots.
 NHD-0216K1Z: Newhaven's drawing: 80 x 36, holes 75 x 31, 16 pins at 2.54 with pin 1 at 8.0 from the left and 2.5 from the top.
 TL6300: the recommended layout in E-Switch's datasheet.
 ESP32-S3-DevKitC-1: Espressif's KiCad library: two rows of 22 pins, 22.86 apart. Pads 23-44 here follow header J3 from the antenna end."""
import os
from schlib import uid
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "hm.pretty"); os.makedirs(OUT, exist_ok=True)
class F:
    def __init__(s, name, descr, attr): s.name, s.o, s.descr, s.attr, s.k = name, [], descr, attr, 0
    def u(s): s.k += 1; return f'(uuid "{uid("fp", s.name, s.k)}")'
    def smd(s, n, x, y, w, h, layers='"F.Cu" "F.Mask" "F.Paste"', r=.2, extra=""): s.o.append(f'(pad "{n}" smd roundrect (at {x} {y}) (size {w} {h}) (layers {layers}) (roundrect_rratio {r}) {extra} {s.u()})')
    def hole(s, n, x, y, w, h, dw, dh=None, shape=None, extra="", layers='"*.Cu" "*.Mask"'):
        sh = shape or ("circle" if w == h else "oval"); d = f"{dw}" if dh is None else f"oval {dw} {dh}"
        s.o.append(f'(pad "{n}" thru_hole {sh} (at {x} {y}) (size {w} {h}) (drill {d}) (layers {layers}) {extra} {s.u()})')
    def poly(s, pts, layer, w=.12): s.o += [f'(fp_line (start {a[0]} {a[1]}) (end {b[0]} {b[1]}) (stroke (width {w}) (type solid)) (layer "{layer}") {s.u()})' for a, b in zip(pts, pts[1:])]
    def box(s, x0, y0, x1, y1, layer, w=.12): s.poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)], layer, w)
    def dot(s, x, y, r=.15): s.o.append(f'(fp_circle (center {x} {y}) (end {x + r} {y}) (stroke (width 0.1) (type solid)) (fill solid) (layer "F.SilkS") {s.u()})')
    def save(s, ry, vy):
        t = lambda k, v, y, l: f'(property "{k}" "{v}" (at 0 {y} 0) (layer "{l}") {s.u()} (effects (font (size 0.8 0.8) (thickness 0.12))))'
        open(f"{OUT}/{s.name}.kicad_mod", "w").write(f'(footprint "{s.name}" (version 20241229) (generator "make_footprints.py") (layer "F.Cu") (descr "{s.descr}") (attr {s.attr})\n' + "\n".join([t("Reference", "REF**", ry, "F.SilkS"), t("Value", s.name, vy, "F.Fab")] + s.o) + "\n)\n")

f = F("SameSky_MJ1-2502", "2.5mm mono jack Same Sky MJ1-2502 with a threaded M4x0.5 neck and nut that clamp to the case wall. Pad 1 sleeve, 2 tip, 3 tip switch, not used. Board edge at y=5.3, body front at y=5.5, case wall from y=5.95", "through_hole")
for n, y in ((1, 4.3), (2, 0), (3, -5.2)): f.hole(n, 0, y, 3.3, 1.4 if n == 1 else 1.7, 2.5, .8)
f.poly([(-3.62, -7.02), (-3.62, 5.1)], "F.SilkS"); f.poly([(3.62, -7.02), (3.62, 5.1)], "F.SilkS"); f.poly([(-3.62, -7.02), (3.62, -7.02)], "F.SilkS"); f.box(-3.5, -6.9, 3.5, 5.5, "F.Fab", .1); f.box(-2, 5.5, 2, 9.1, "F.Fab", .1); f.box(-3.8, -7.2, 3.8, 5.6, "F.CrtYd", .05)
f.save(-8, 2)

f = F("Bourns_SRP1038A", "Shielded coil, Bourns SRP1038A, 11 x 10 x 4mm", "smd")
f.smd(1, -4.75, 0, 4.1, 3.5, r=.05); f.smd(2, 4.75, 0, 4.1, 3.5, r=.05)
for y in (-5.2, 5.2): f.poly([(-5.7, y), (5.7, y)], "F.SilkS")
f.box(-5.5, -5, 5.5, 5, "F.Fab", .1); f.box(-7.05, -5.5, 7.05, 5.5, "F.CrtYd", .05)
f.save(-6.6, 6.6)

f = F("Omega_PCC-SMP", "Miniature thermocouple socket, Omega PCC-SMP. Pad 1 yellow +, pad 2 red -. The two front posts are mounting only. Board edge at y=-15.24, as on the v4.3", "through_hole")
f.hole(1, -6.858, 0, 2.7, 2.7, 1.78); f.hole(2, 6.858, 0, 2.7, 2.7, 1.78); f.hole("", -7.874, -13.462, 2.7, 2.7, 1.78); f.hole("", 7.874, -13.462, 2.7, 2.7, 1.78)
f.poly([(-7.62, -11.8), (-7.62, -1.6)], "F.SilkS"); f.poly([(7.62, -11.8), (7.62, -1.6)], "F.SilkS"); f.poly([(-5.6, 1.27), (5.6, 1.27)], "F.SilkS"); f.box(-7.62, -19.05, 7.62, 1.27, "F.Fab", .1); f.box(-9.2, -15.2, 9.2, 1.7, "F.CrtYd", .05)
f.save(2.6, -7)

f = F("ESP32-S3-DevKitC-1_sockets", "Two 22 pin 2.54mm sockets, 22.86mm apart, for an ESP32-S3-DevKitC-1. Pad 1 is 3V3 at the antenna end; 23 to 44 run down the other row from the antenna end", "through_hole")
for i in range(22):
    f.hole(i + 1, 0, round(2.54 * i, 2), 1.7, 1.7, 1.0, shape="rect" if i == 0 else None); f.hole(i + 23, 22.86, round(2.54 * i, 2), 1.7, 1.7, 1.0)
for x in (0, 22.86): f.box(x - 1.27, -1.27, x + 1.27, 54.61, "F.SilkS"); f.box(x - 1.52, -1.52, x + 1.52, 54.86, "F.CrtYd", .05)
f.box(-1.32, -1.1, 24.18, 62.8, "F.Fab", .1); f.box(2.43, -7.01, 20.43, -1.1, "F.Fab", .1)
f.save(56, 58)
f = F("LCD_16x2_80x36mm", "16x2 character screen, 80 x 36mm, Newhaven NHD-0216K1Z and the many modules of the same size. On 6mm standoffs with M2 screws; the unnumbered holes take the screws. Drawn as seen from the screen's front", "through_hole")
for i in range(16): f.hole(i + 1, round(2.54 * i, 2), 0, 1.8, 1.8, 1.0, shape="rect" if i == 0 else None)
for x in (-5.5, 69.5):
    for y in (0, 31): f.o.append(f'(pad "" np_thru_hole circle (at {x} {y}) (size 2.3 2.3) (drill 2.3) (layers "*.Cu" "*.Mask") {f.u()})')
f.box(-8, -2.5, 72, 33.5, "F.SilkS"); f.box(-8, -2.5, 72, 33.5, "F.Fab", .1); f.box(-1, 7.5, 65, 23.5, "F.Fab", .1); f.box(-8.25, -2.75, 72.25, 33.75, "F.CrtYd", .05)
f.save(-3.5, 28)
f = F("ESwitch_TL6300", "Sealed 12 x 12mm button, E-Switch TL6300, with holes for its two locating pegs. Legs 1 and 2 each come out on both sides", "through_hole")
for n, y in ((1, 0), (2, 5)):
    for x in (0, 12.5): f.hole(n, x, y, 2.6, 1.9, 1.3)
for y in (-2, 7): f.o.append(f'(pad "" np_thru_hole circle (at 6.25 {y}) (size 1.75 1.75) (drill 1.75) (layers "*.Cu" "*.Mask") {f.u()})')
f.box(.25, -3.5, 12.25, 8.5, "F.Fab", .1); f.poly([(.1, -1.3), (.1, -3.65), (12.4, -3.65), (12.4, -1.3)], "F.SilkS"); f.poly([(.1, 6.3), (.1, 8.65), (12.4, 8.65), (12.4, 6.3)], "F.SilkS"); f.box(-1.55, -3.9, 14.05, 8.9, "F.CrtYd", .05)
f.save(-5, 10)
open(f"{OUT}/../fp-lib-table", "w").write('(fp_lib_table\n  (version 7)\n  (lib (name "hm")(type "KiCad")(uri "${KIPRJMOD}/hm.pretty")(options "")(descr "HeaterMeter ESP32"))\n)\n')
