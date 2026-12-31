#!/usr/bin/env python3
"""Writes hm.pretty: the footprints KiCad's own library doesn't have. Run: python3 make_footprints.py
Sources, all in mm:
 TPS25940 (RVC0020A) and LM61430 (RJR0014A): TI's land pattern numbers, compared across several published KiCad copies.
 MJ1-2503A and PCC-SMP: Bryan Mayland's HeaterMeter v4.3.5 library (eagle/Base/HeaterMeterPI.pretty). PCC-SMP also compared with Digi-Key's.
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

f = F("TI_RVC0020A_WQFN-20_3x4mm", "TPS25940: 20 pin 3x4mm WQFN with thermal pad and vias", "smd")
for i in range(6): f.smd(i + 1, -1.4, -1.25 + .5 * i, .6, .2); f.smd(16 - i, 1.4, -1.25 + .5 * i, .6, .2)
for i in range(4): f.smd(7 + i, -.75 + .5 * i, 1.9, .2, .6); f.smd(20 - i, -.75 + .5 * i, -1.9, .2, .6)
f.smd(21, 0, 0, 1.6, 2.6, '"F.Cu" "F.Mask"', .05, "(zone_connect 2)")
for x, y in ((0, -.9), (0, 0), (0, .9), (-.58, 0), (.58, 0)): f.hole(21, x, y, .5, .5, .3, layers='"*.Cu"', extra="(zone_connect 2)")   # no solder paste over the holes, and the back is covered by solder mask
for x in (-.48, .48):
    for y in (-.72, .72): f.smd("", x, y, .54, .9, '"F.Paste"', .1)
f.box(-1.5, -2, 1.5, 2, "F.Fab", .1); f.box(-2, -2.5, 2, 2.5, "F.CrtYd", .05); f.poly([(-1.1, -2.1), (-1.6, -2.1)], "F.SilkS"); f.poly([(1.1, -2.1), (1.6, -2.1), (1.6, -1.55)], "F.SilkS"); f.poly([(-1.6, 1.55), (-1.6, 2.1), (-1.1, 2.1)], "F.SilkS"); f.poly([(1.6, 1.55), (1.6, 2.1), (1.1, 2.1)], "F.SilkS"); f.dot(-2.1, -1.65)
f.save(-3.2, 3.2)

f = F("TI_RJR0014A_VQFN-HR-14_4x3.5mm", "LM61430-Q1: 14 pin 4x3.5mm HotRod QFN. Corner pads 1, 5, 9 and 11 are L-shaped", "smd")
for n, s in ((1, -1), (5, 1)): f.smd(n, -1.85, s * 1.15, .7, .4, r=.1); f.smd(n, -1.65, s * 1.45, .3, 1.0, r=.1)
for n, s in ((11, -1), (9, 1)): f.smd(n, 1.8, s * 1.15, .8, .4, r=.1); f.smd(n, 1.625, s * 1.45, .35, 1.0, r=.1)
for n, y, h in ((2, -.525, .25), (3, 0, .3), (4, .525, .25)): f.smd(n, -1.85, y, .7, h)
for s, a, b, c in ((1, 6, 7, 8), (-1, 14, 13, 12)): f.smd(a, -1.125, s * 1.6, .25, .7); f.smd(b, -.625, s * 1.6, .25, .7); f.smd(c, .45, s * 1.45, .4, 1.0)
f.smd(10, 1.0, 0, 2.4, .4)
f.box(-2, -1.75, 2, 1.75, "F.Fab", .1); f.box(-2.45, -2.2, 2.45, 2.2, "F.CrtYd", .05); f.poly([(-.3, -2.1), (.1, -2.1)], "F.SilkS"); f.poly([(-.3, 2.1), (.1, 2.1)], "F.SilkS"); f.poly([(2.15, -.7), (2.15, .7)], "F.SilkS"); f.dot(-2.35, -1.75)
f.save(-3, 3)

f = F("CUI_MJ1-2503A", "2.5mm mono jack Same Sky (CUI) MJ1-2503A. Pad 1 sleeve, 2 tip, 3 not used. Peg hole at the centre. The board edge sits at y=3.28, as on the v4.3.5", "through_hole")
f.hole(1, 0, -4.5, 2.5, 1.8, 1.5, .8); f.hole(2, 1.85, -2.5, 1.8, 2.5, .8, 1.5); f.hole(3, -1.85, -2.5, 1.8, 2.5, .8, 1.5)
f.o.append(f'(pad "" np_thru_hole circle (at 0 0) (size 1.2 1.2) (drill 1.2) (layers "*.Cu" "*.Mask") {f.u()})')
f.poly([(-2.5, -.9), (-2.5, 3)], "F.SilkS"); f.poly([(2.5, -.9), (2.5, 3)], "F.SilkS"); f.box(-2.5, -4.3, 2.5, 3.5, "F.Fab", .1); f.box(-2, 3.5, 2, 6.5, "F.Fab", .1); f.box(-3.1, -5.7, 3.1, 3.5, "F.CrtYd", .05)
f.save(-6.6, 1)

f = F("Omega_PCC-SMP", "Miniature thermocouple socket, Omega PCC-SMP. Pad 1 yellow +, pad 2 red -. The two front posts are mounting only. Board edge at y=-15.24, as on the v4.3", "through_hole")
f.hole(1, -6.858, 0, 2, 2.7, 1, 1.7); f.hole(2, 6.858, 0, 2, 2.7, 1, 1.7); f.hole("", -7.874, -13.462, 2, 2.7, 1, 1.7); f.hole("", 7.874, -13.462, 2, 2.7, 1, 1.7)
f.poly([(-7.62, -11.8), (-7.62, -1.6)], "F.SilkS"); f.poly([(7.62, -11.8), (7.62, -1.6)], "F.SilkS"); f.poly([(-5.6, 1.27), (5.6, 1.27)], "F.SilkS"); f.box(-7.62, -19.05, 7.62, 1.27, "F.Fab", .1); f.box(-9.2, -15.2, 9.2, 1.7, "F.CrtYd", .05)
f.save(2.6, -7)

f = F("ESP32-S3-DevKitC-1_sockets", "Two 22 pin 2.54mm sockets, 22.86mm apart, for an ESP32-S3-DevKitC-1. Pad 1 is 3V3 at the antenna end; 23 to 44 run down the other row from the antenna end", "through_hole")
for i in range(22):
    f.hole(i + 1, 0, round(2.54 * i, 2), 1.7, 1.7, 1.0, shape="rect" if i == 0 else None); f.hole(i + 23, 22.86, round(2.54 * i, 2), 1.7, 1.7, 1.0)
for x in (0, 22.86): f.box(x - 1.27, -1.27, x + 1.27, 54.61, "F.SilkS"); f.box(x - 1.52, -1.52, x + 1.52, 54.86, "F.CrtYd", .05)
f.box(-1.32, -1.1, 24.18, 62.8, "F.Fab", .1); f.box(2.43, -7.01, 20.43, -1.1, "F.Fab", .1)
f.save(56, 58)
open(f"{OUT}/../fp-lib-table", "w").write('(fp_lib_table\n  (version 7)\n  (lib (name "hm")(type "KiCad")(uri "${KIPRJMOD}/hm.pretty")(options "")(descr "HeaterMeter ESP32"))\n)\n')
