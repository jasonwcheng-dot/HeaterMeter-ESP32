#!/usr/bin/env python3
"""Calculated checks for the daughter board: set voltages, power budget, stress on every part, heat, logic levels.
Reads the parts and connections from make_schematic.py, so it follows the schematic. Run: python3 calcs.py
Chip numbers are datasheet limits unless a line says "assumed"."""
import os, re, sys
from itertools import product
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + "/../kicad/tools")
from make_schematic import D
bad = []
AMB = 65                                  # air inside the case, C
pins = {(r, p): n for n, ps in D.want.items() for r, p in ps}
val = {r: v[1] for r, v in D.parts.items()}
def ohm(s): m = re.match(r"([\d.]+)([kMR]?)", s); return float(m[1]) * {"": 1, "R": 1, "k": 1e3, "M": 1e6}[m[2]]
def farad(s): m = re.match(r"([\d.]+)([unp])", s); return float(m[1]) * {"u": 1e-6, "n": 1e-9, "p": 1e-12}[m[2]]
fitted = lambda r: "DNP" not in val[r]
def res(a, b):
    if {a, b} == {"OVPB", "GND"}: return res(a, "OVPB_LO") + res("OVPB_LO", b)   # two resistors in series
    r = [x for x in val if re.match(r"R\d", x) and fitted(x) and {pins.get((x, "1")), pins.get((x, "2"))} == {a, b}]; assert len(r) == 1 or (len(r) == 2 and "FBB" in (a, b)), (a, b, r); return 1 / sum(1 / ohm(val[x]) for x in r)   # R16 and R97 are in parallel
def head(t): print("\n" + t + "\n" + "-" * len(t))
def check(what, v, unit, lo=None, hi=None, note=""):
    ok = (lo is None or v >= lo) and (hi is None or v <= hi); (ok or bad.append(what))
    print(f"{'ok  ' if ok else 'FAIL'} {what:66s} {v:8.3f} {unit:4s} {'' if lo is None else f'min {lo:g} '}{'' if hi is None else f'max {hi:g}'} {note}")
def spread(f, *rs, tol):
    v = [f(*[r * (1 + s * t) for r, s, t in zip(rs, c, tol)]) for c in product((-1, 1), repeat=len(rs))]; return min(v), max(v)

head("1. Voltages and limits set by resistors, worst case")
FB = (.772, .828)                         # TPS54331 over its whole temperature range
def fbk(rail, node, tol, extra=None):
    t, b = res(rail, node), res(node, "GND")
    if extra is None: f = lambda vf: spread(lambda x, y: vf * (1 + x / y) + 1e-7 * x, t, b, tol=(tol,) * 2)
    else: f = lambda vf: spread(lambda x, y, z: vf + x * (vf / y + (vf - extra[0]) / z), t, b, extra[1], tol=(tol,) * 3)
    return f(FB[0])[0], f(FB[1])[1]
def trip(rail, node, tol, th=(1.17, 1.22)): t, b = res(rail, node), res(node, "GND"); return spread(lambda x, y: th[0] * (1 + x / y) - 1e-7 * x, t, b, tol=(tol,) * 2)[0], spread(lambda x, y: th[1] * (1 + x / y) + 1e-7 * x, t, b, tol=(tol,) * 2)[1]
v5 = fbk("5V_RAW", "FB5", .01); check("5V_RAW lowest", v5[0], "V", lo=4.9); check("5V_RAW highest", v5[1], "V", hi=5.5)
o5 = trip("5V_RAW", "OVP5", .01); check("5V fuse: gap from highest output to lowest overvoltage trip", o5[0] - v5[1], "V", lo=.25); check("5V fuse: highest trip", o5[1], "V", hi=6.5, note="ESP32 board regulator and AHCT logic stand 6V or more, D5 takes off 0.4V")
r5 = trip("5V_RAW", "OVP5", .01, (1.08, 1.13)); check("5V fuse switches back on by itself after an overvoltage cutoff: gap to the highest 5V", r5[0] - v5[1], "V", lo=.05, note="it feeds the ESP32, so nothing else could restart it"); u5 = trip("5V_RAW", "UVLO5", .01, (1.18, 1.22)); check("5V fuse turns on below the lowest 5V", u5[1], "V", hi=v5[0] - .2)
s = res("BLW_VSET", "VSET_FILT") + res("VSET_FILT", "FBB"); top = fbk("BLW_RAW", "FBB", .001, (0, s)); VMIN = 4.8; low = fbk("BLW_RAW", "FBB", .001, (3.3 * 1.02 * (11.43 - VMIN) / (11.43 - 4.80), s)); bot = fbk("BLW_RAW", "FBB", .001, (3.3, s))
check("Blower supply highest, PWM pin at 0V", top[1], "V", hi=12); check("Blower supply at the same setting, lowest", top[0], "V", lo=11); check(f"Blower supply set to {VMIN}V, the firmware's floor: lowest", low[0], "V", lo=3.0, note="the blower fuse needs 2.7V. Includes 2% on the 3.3V rail"); check("Blower supply lowest setting, highest", bot[1], "V", hi=5.5)
check("Blower supply highest if the PWM pin floats", fbk("BLW_RAW", "FBB", .001)[1], "V", hi=11)
ob = trip("BLW_RAW", "OVPB", .0015); check("Blower fuse: gap from highest output to lowest overvoltage trip", ob[0] - top[1], "V", lo=.3, note="load switching is simulated in sims.py"); RISE = .19 + .05 + .04; check("Blower fuse: gap left at an 11.2V setting after a 1.5A blower switches off", ob[0] - top[1] * 11.2 / 11.43 - RISE, "V", lo=.25, note="0.19V rise, 0.09V ripple peaks, both from sims.py. The firmware must not ask for more than 11.2V"); check("Blower fuse: highest trip", ob[1], "V", hi=13.2)
DUTY = .90; RDS = .15; duty = (14.25 - .3 - 1.5 * RDS) * DUTY - .06 - .5 * (1 - DUTY); check("Blower supply can still reach its highest setting from 14.25V", duty, "V", lo=top[1], note="90% largest duty, TI minimum"); print(f"info If the input were only 11.4V, the blower gets at most about {(11.4 - .3 - 1.5 * RDS) * DUTY - .1:.1f}V")
ACC = {"ILIMB": (1.83 / 2.004 * .99, 2.147 / 2.004 * 1.01), "ILIMS": (.949 / 1.005 * .99, 1.051 / 1.005 * 1.01), "ILIM5": (1.83 / 2.004 * .99, 2.147 / 2.004 * 1.01)}   # TI: at 453 ohm and at 909 ohm, plus the 1% resistor
lim = {n: tuple((903 / res(n, "GND") + .0112) * k for k in (a, 1, b)) for n, (a, b) in ACC.items()}; IB, IS, I5 = lim["ILIMB"], lim["ILIMS"], lim["ILIM5"]
check("Blower current limit, lowest", IB[0], "A", lo=1.5, note=f"nominal {IB[1]:.2f}, highest {IB[2]:.2f}. The largest blower is 1.5A. The chip can overheat while it holds this limit with 12V across it, so the firmware must start slowly"); check("Servo limit, lowest", IS[0], "A", lo=.9)
Rz, Rh = res("ON_REF", "ON_BASE"), res("Q1_OUT", "ON_BASE")
on = lambda vz, vbe: vz + vbe + Rz * (vbe / res("ON_BASE", "GND") + vbe / Rh + 5e-6)
off = lambda vbe: vbe * (1 + Rh / res("ON_BASE", "GND"))          # once Q1 is on, R80 from the output holds it on alone
ZEN = (8.5 - .15, 9.6)       # BZT52C9V1: 8.5 to 9.6V at 5mA, a little less at the 0.2mA here (assumed)
check("Q1 stays off on a 9V charger (9.45V)", on(ZEN[0], .55), "V", lo=9.5); check("Q1 turns on below the lowest 12V supply (11.4V)", on(ZEN[1], .7), "V", hi=11.4)
check("Q1 turns off again, lowest", off(.5), "V", lo=5, note="the 5V supply has already failed here, so the load is gone"); check("Q1 turns off again, highest", off(.72), "V", hi=9, note="well below the turn-on point, so Q1 is never left half on")
rg = res("Q1_GATE", "Q1_PULL") ; rs = res("VIN", "Q1_GATE"); f = rs / (rs + rg)
check("Q1 gate drive at 11.4V", 11.4 * f, "V", lo=6); check("Q1 gate drive at 21V", 21 * f, "V", hi=18, note="rated 20V")

head("2. Power budget")
rows = [("ESP32 board, probes, logic (3.3V)", .13, .42), ("Screen and buzzer", .06, .30), ("5V logic", .005, .02)]; i5 = [sum(r[k] for r in rows) for k in (1, 2)]     # Wi-Fi average and backlight assumed
for r in rows: print(f"     {r[0]:44s} {r[1] * 1e3:6.0f} mA typical {r[2] * 1e3:6.0f} mA peak")
check("+5V rail peak load against the 5V fuse's lowest limit", i5[1], "A", hi=I5[0])
check("+5V rail at peak load, lowest", v5[0] - i5[1] * .135 - .5, "V", lo=3.3 + .61 + .3, note="the ESP32 board's regulator needs 3.91V. D5 drop 0.5V")
check("Screen supply at peak load, lowest", v5[0] - i5[1] * .135 - .3 * .3, "V", lo=4.5, note="Newhaven: 4.5 to 5.5V. 0.3 ohm for the resettable fuse"); check("Screen supply, highest", v5[1], "V", hi=5.5)
tot = lambda b, sv, k: top[1] * b / .91 + v5[1] * (sv + i5[k]) / .85        # TPS54331 efficiency from TI's curves, low end
for name, p in (("typical blower 0.5A, no servo", tot(.5, 0, 0)), ("full 1.5A blower, no servo", tot(1.5, 0, 0)), ("full 1.5A blower, Wi-Fi and screen peaks", tot(1.5, 0, 1))): check(f"15V input power: {name}", p, "W", hi=30, note=f"{p / 15:.2f} A")
p = tot(1.5, IS[2], 1); print(f"info Blower 1.5A + stalled servo + every peak: {p:.0f} W. A 30W charger can shut off, so the firmware must not move the servo at full blower power"); 
print("info U12 asks for 15V at 2A, and takes up to 3A. TI's ranges for the TPS25730D's setting pins, as a share of LDO_3V3:")
for pin, what, a, b in (("ADCIN1", "lowest voltage 15V", .1425, .2372), ("ADCIN2", "highest voltage 15V", .3672, .7064), ("ADCIN3", "needs 2A", .0723, .1425), ("ADCIN4", "takes up to 3A", .0229, .0722)):
    lo_, hi_ = spread(lambda x, y: y / (x + y), res("LDO_3V3", pin), res(pin, "GND"), tol=(.01, .01)); check(f"{pin}, {what}: lowest", lo_, "", lo=a + .004); check(f"{pin}, {what}: highest", hi_, "", hi=b - .004)
check("USB-C jack current at every peak", tot(1.5, 0, 1) / 14.25, "A", hi=3 * .7, note="USB4085 rated 5A now, 3A in its first revision"); check("U12 switch heat at 3A", 9 * .029, "W", hi=.5, note="TI: 29 mOhm at 125C, rated 6A at 65C")
check("5V converter total load, both fuses at their highest limits", IS[2] + I5[2], "A", hi=3.0); check("Blower converter load at its fuse's highest limit", IB[2], "A", hi=3.0)
N0 = {"5": 5.2, "B": 11.43}
a, b = res("V15", "EN_5"), res("EN_5", "GND"); check("5V converter starts above 6.5V, so it isn't held at full duty while V15 rises", 1.25 * (1 + a / b) - 1e-6 * a, "V", lo=6.5, hi=9); check("5V converter keeps running at the weak charger's lowest 15V rail (8.7V), stops at", 1.25 * (1 + a / b) - 4e-6 * a, "V", hi=7.5); check("its EN pin at 21V", 21 * b / (a + b), "V", hi=6 * .7, note="rated 6V"); r1, r2 = res("V15", "EN_B"), res("EN_B", "GND"); start = lambda ven, k: ven * (1 + r1 / r2 * k) - 1e-6 * r1; check("Blower converter starts below the lowest 12V supply", start(1.35, 1.02), "V", hi=11.2, note=f"nominal {start(1.25, 1):.1f}V. TI: 1.25V typical, 1.35V highest"); check("Blower converter stops above Q1's turn-off point, nominal", start(1.25, 1) - 3e-6 * r1, "V", lo=off(.72) + .3); check("EN pin at 21V", 21 * r2 / (r1 + r2), "V", hi=6 * .7, note="rated 6V")
def pk(vin, vo, i, L=10e-6 * .8): d = (vo + .5) / vin; return i + (vin - vo) * d / L / 456e3 / 2
check("5V converter peak switch current", pk(15.75, 5.2, IS[2] + I5[2]), "A", hi=3.5, note="chip's lowest current limit"); check("Blower converter peak switch current", pk(15.75, 7, IB[2]), "A", hi=3.5)
for k, rail in (("5", "5V_RAW"), ("B", "BLW_RAW")):
    css = next(farad(val[r]) for r in val if r[0] == "C" and {pins.get((r, "1")), pins.get((r, "2"))} == {"CSS" + k, "GND"}); tss = css * .8 / 2e-6; check(f"{rail} soft start time", tss * 1e3, "ms", lo=1, hi=10); check(f"{rail} current that fills its output capacitors meanwhile", 710e-6 * 1.2 * N0[k] / tss, "A", hi=1.5)

head("3. Voltage and power in every resistor and capacitor")
# highest voltage each net can reach: normal, and with one fault. Anything unlisted is a signal of 3.4V or less
N = dict(GND=(0, 0), CABLE_GND=(.14, .14), VBUS=(15.75, 21), VIN_RAW=(15.75, 21), CC1=(5.5, 21), CC2=(5.5, 21), LDO_1V5=(1.6, 1.65), VIN=(15.75, 21), V15=(15.75, 21), Q1_GATE=(15.75, 21), Q1_OUT=(15.75, 21), Q1_PULL=(15.75, 21), ON_REF=(6, 12.4), ON_BASE=(.5, .8), LED_15V=(2.2, 2.5), SW5=(15.75, 21), SWB=(15.75, 21),
    **{"5V_RAW": (5.44, 16), "5V_FUSED": (5.44, 6.5), "+5V": (5.2, 6.1), "PANEL_5V": (5.2, 6.1), "SDA_5V": (5.2, 6.1), "SCL_5V": (5.2, 6.1), "BUZZER_N": (5.2, 6.1), "BLOWER+": (11.9, 13.5), "FAN_PWM_OUT": (5.2, 13.5), "FAN_DRAIN": (5.2, 13.5)}, BLW_RAW=(11.9, 19.5), SERVO_5V=(5.2, 13.5), SERVO_FUSED=(5.44, 6.5), SERVO_OUT=(5.2, 13.5), SERVO_CLAMP=(5.2, 5.9), SERVO_BUF=(5.2, 5.5), TACH_IN=(3.4, 13.5), RJ45_SPARE=(0, 13.5), FAN_SENSE=(.7, .8), FB5=(.83, 2.6), FBB=(.83, 1.5),
    PIT_JACK=(3.4, 13.5), FOOD1_JACK=(3.4, 13.5), FOOD2_JACK=(3.4, 13.5), FOOD3_JACK=(3.4, 13.5), TC_P=(3.4, 13.5), TC_N=(3.4, 13.5))
nv = lambda n, k: N.get(n, (3.4, 3.9))[k]
for d, hi_, lo_ in (("VSW_SENSE", "V15", "GND"), ("OVPB", "BLW_RAW", "GND"), ("OVP5", "5V_RAW", "GND"), ("UVLO5", "5V_RAW", "GND"), ("OVPS", "5V_RAW", "GND"), ("BLW_V_ADC", "BLOWER+", "GND")): x, y = res(hi_, d), res(d, lo_); N[d] = tuple(nv(hi_, k) * y / (x + y) for k in (0, 1))
FIX = {("SERVO_CLAMP", "SERVO_OUT"): (5.2, 13.2), ("BOOT5", "SW5"): (6, 8), ("BOOTB", "SWB"): (6, 8), ("LED_15V", "V15"): (13.8, 19), ("SERVO_BUF", "SERVO_CLAMP"): (.6, 1.3), ("TACH_CLAMP", "TACH_IN"): (3.4, 13.2), ("CABLE_GND", "GND"): (.14, .14), ("+3V3", "+3V3A"): (.06, .10)}   # R61 only sees the few mA the probe supply draws
FIX |= {("FAN_DRAIN", "FAN_PWM_OUT"): (.3, .5)} | {(f"{n}_ADC", f"{n}_JACK"): (3.4, 9.6) for n in ("PIT", "FOOD1", "FOOD2", "FOOD3")} | {("+3V3A", f"{n}_JACK"): (3.4, 10.2) for n in ("PIT", "FOOD1", "FOOD2", "FOOD3")} | {("TC_FP", "TC_P"): (.1, 9.6), ("TC_FN", "TC_N"): (.1, 9.6)}
DIV = {"VSW_SENSE", "OVPB", "OVPB_LO", "OVP5", "UVLO5", "OVPS", "BLW_V_ADC", "FB5", "FBB", "Q1_GATE"}
def across(a, b, k):
    if a in DIV and b != "GND": a, b = b, a
    return abs(nv(a, k) - nv(b, k)) if b in DIV and b != "Q1_GATE" else max(nv(a, k), nv(b, k))
wR, wC = [], []
for r, v in val.items():
    if not re.match(r"[RC]\d", r) or not fitted(r) or r == "R200": continue
    a, b = sorted((pins[r, "1"], pins[r, "2"])); x = FIX.get((a, b)) or tuple(across(a, b, k) for k in (0, 1))
    if r[0] == "R": rate = .6 if "0.6W" in v else .1 if "0603" in D.parts[r][2] else .25; hot = rate * (1 - (AMB + 10 - 70) / 85); wR.append((x[1] ** 2 / ohm(v) / hot, r, v, a, b, x[0] ** 2 / ohm(v), x[1] ** 2 / ohm(v), hot, x[1] / 250))
    else: vr = float(re.search(r"(\d+)V", v)[1]); wC.append((x[0] / vr, x[1] / vr, r, v, a, b, x[0], x[1]))
print("Resistors: rated 0.25W unless marked, 0.1W for the factory-fitted ones, reduced for 75C. Worst eight of", len(wR))
for u, r, v, a, b, p0, p1, hot, vu in sorted(wR, reverse=True)[:8]: check(f"{r} {v}, {a} to {b}: one-fault power", p1 * 1e3, "mW", hi=.7 * hot * 1e3, note=f"normal {p0 * 1e3:.1f} mW")
check("Highest resistor voltage as a share of its rating", max(w[8] for w in wR), "", hi=.6); check("R200 current sensing, both fuses at their highest limits", (IB[2] + IS[2]) ** 2 * .05, "W", hi=.6, note="1W part")
print("Capacitors: normal voltage under 55% of rating, one-fault voltage under 80%. Worst six of", len(wC))
for u0, u1, r, v, a, b, x0, x1 in sorted(wC, reverse=True)[:6]: check(f"{r} {v}, {a} to {b}", u0 * 100, "%", hi=55, note=f"{x0:.1f} V normal, {x1:.1f} V one fault")
u = max(wC, key=lambda w: w[1]); check(f"Highest one-fault voltage: {u[2]} {u[3]}, {u[4]}", u[1] * 100, "%", hi=80)
rip = lambda vin, vo, i: i * ((vo / vin) * (1 - vo / vin)) ** .5
check("Input capacitor ripple current, blower converter", rip(15, 7.5, 1.5), "A", hi=1.33 * .7, note="EEU-FR1V331U: 1.33A at 100kHz, 105C"); check("Input capacitor ripple current, 5V converter", rip(15, 5.3, IS[2] + I5[2]), "A", hi=1.33, note="servo stalled, short term")
life = 5000 * 2 ** ((105 - AMB - 10) / 10) / 8766; check("Electrolytic capacitor life at 65C air plus 10C ripple heating", life, "yr", lo=4, note="running nonstop")

head("4. Heat in every part that dissipates more than 10 mW, at 65C inside the case")
def buck(vin, vo, i): d = min((vo + .5) / vin, DUTY); return i * i * d * RDS + .5 * vin * i * 40e-9 * 684e3 + vin * .001 + i * d * .01    # hot switch resistance, highest frequency; 40ns of switching edges assumed
def di(vin, vo, i, vf, th):       # catch diode: conduction, plus leakage that grows with its own heat. PDS560: 30mA at most at 125C and 60V, 2mA typical. 10mA assumed at 15V, doubling every 12C
    p = i * (1 - vo / vin) * vf; t = AMB
    for _ in range(200): t = AMB + th * (p + vin * min(vo / vin, 1) * 10e-3 * 2 ** ((min(t, 300) - 125) / 12))
    return (t - AMB) / th
T5 = I5[2] + IS[2]
H = [ # ref, what, highest continuous W, worst fault or peak W, C/W, max C, source of C/W
 ("U1", "5V converter", buck(15, 5.2, .75), buck(15, 5.2, T5), 48.7, 125, "TI, standard test board"),
 ("U3", "Blower converter", buck(15, 11.4, 1.5), buck(15, 11.4, IB[2]), 48.7, 125, "TI, standard test board"),
 ("U2", "5V fuse", .131 * i5[0] ** 2, .131 * i5[1] ** 2, 52.7, 125, "TI, pad soldered down"),
 ("U4", "Blower fuse, 1.2A average blower", .131 * 1.2 ** 2, .131 * 1.2 ** 2, 52.7, 125, "TI, standard test board"),
 ("U4", "Blower fuse, 1.5A blower at full speed", .131 * 1.5 ** 2, .131 * 1.5 ** 2, 52.7, 125, "TI, standard test board"),
 ("U7", "Servo fuse", .131 * .3 ** 2, .131 * IS[2] ** 2, 52.7, 125, "TI, pad soldered down"),
 ("U4 fault", "Blower overload, pin 5 pulled down to 6V", .131 * 1.5 ** 2, 5.5 * IB[1], 52.7, 125, "TI, pad soldered down. Shuts itself off"),
 ("U7 fault", "Servo stalled hard, pin 3 pulled down to 2V", .01, 3.2 * IS[1], 52.7, 125, "TI, pad soldered down. Shuts itself off"),
 ("Q1", "Input transistor", .02 * 1.7 * 1.7 ** 2, 1.0, 50, 175, "Vishay, tab soldered to copper. Worst: weak supply, 1W allowed in sims.py"),
 ("D4", "5V converter diode", di(15, 5.2, .75, .42, 58), di(15, 5.2, T5, .48, 58), 58, 150, "simulated on this board, alone. Leakage included"),
 ("D6", "Blower converter diode, half speed", max(di(15, v, 1.5, .46, 58) for v in (6, 8, 11.4)), max(di(15, v, IB[2], .48, 58) for v in (6, 8, 11.4)), 58, 150, "simulated on this board, alone. Leakage included"),
 ("D5", "Diode to +5V", .45 * i5[0], .5 * i5[1], 80, 150, "assumed"),
 ("D14", "Diode to the servo", .45 * .3, .5 * IS[2], 80, 150, "assumed"),
 ("L1", "5V inductor", .030 * 1.4 * .75 ** 2 + .15, .030 * 1.4 * T5 ** 2 + .2, 40, 125, "assumed; core loss assumed"),
 ("L2", "Blower inductor", .030 * 1.4 * 1.5 ** 2 + .2, .030 * 1.4 * IB[2] ** 2 + .2, 40, 125, "assumed; core loss assumed"),
 ("F1", "Input fuse", .02 * 1.7 ** 2, .02 * 2.6 ** 2, 100, 125, "assumed"),
 ("R200", "Cable current sensing resistor", .05 * 1.5 ** 2, .05 * (IB[2] + IS[2]) ** 2, 100, 170, "assumed"),
 ("U12", "USB-C 15V chip", .029 * 1.7 ** 2, .029 * 9, 57.4, 125, "TI"),
 ("ESP32 reg.", "3.3V regulator on the ESP32 board, normal Wi-Fi", 1.4 * .13, 1.6 * .20, 117, 125, "SG Micro"),
 ("  same", "  radio transmitting nonstop (test mode only)", 1.4 * .34, 1.5 * .37, 117, 125, "SG Micro"),
 ("Q3", "Fan speed output, cable shorted to 12V", .001, .7 / res("FAN_SENSE", "GND") * 12.8, 350, 150, "onsemi"),
 ("R40", "Servo signal resistor, cable shorted to 12V", .001, 13.2 ** 2 / 1.2e3, 250, 155, "assumed, 1206"),
 ("U5,U6,U8", "Logic (each)", .001, .005, 80, 125, "assumed")]
print(f"{'part':10s} {'':50s} {'steady':>7s} {'worst':>7s} {'temp':>5s} {'max':>4s} {'used':>5s}")
for ref, what, p0, p1, th, tm, src in H:
    tj = AMB + p1 * th; use = p1 * th / (tm - AMB); tj = min(tj, 155) if "fault" in ref else tj; f = "OVER" if use > 1 else "NEAR MAX" if use > .8 else "WATCH" if use > .5 else "ok"
    print(f"{ref:10s} {what:50s} {p0:6.2f}W {p1:6.2f}W {tj:4.0f}C {tm:3.0f}C {use:5.0%} {f:9s} {th:g} C/W, {src}")
print("fault rows: the chip switches itself off near 155C, so the temperature stops there")
print("steady = highest continuous load. worst = fault or short peak; temp and used are for the worst case")
print("info RJ45 contact: 1.5A of 1.5A rated at full blower power. AT MAX, and likely over in 65C air: ratings are given near room temperature")
print(f"info Input: {tot(1.5, 0, 1) / 14.25:.1f}A. Fuse F1: 5A x 75% = 3.75A usable")

head("5. Signal levels between chips (3.3V rail at its low end, 3.2V)")
V = 3.2; drv = lambda i: V - i * 66          # ESP32 pin: about 17 ohm, taken four times worse
def hi(what, voh, vih): check(what + ": high", voh - vih, "V", lo=.2, note=f"{voh:.2f} V sent, {vih:.2f} V needed")
def lo(what, vol, vil): check(what + ": low", vil - vol, "V", lo=.2, note=f"{vol:.2f} V sent, {vil:.2f} V allowed")
hi("ESP32 to the timer and AND gates (HC logic)", drv(V / 1e4), .7 * V + .1); lo("ESP32 to the timer and AND gates", .1, .2 * V)
hi("AND gate to the electronic fuses", V - .2, 1.22); lo("AND gate to the electronic fuses", .3, .53)
hi("Servo signal into the 5V buffer", drv(V / 1e4), 2.0); hi("Servo signal out at the lowest 5V (4.39V), 5V servo input (assumed 3.0V)", 4.39 - .2, 3.0)
f = res("+3V3", "SERVO_FLT"); s = res("SERVO_FLT", "SERVO_FAULT"); hi("Fuse fault to ESP32", V - (f + s) * 1e-6, .75 * V); lo("Fuse fault to ESP32", .1, .25 * V)
t = res("TACH_IN", "TACH_CLAMP") + res("+3V3", "TACH_IN"); LEAK = 7.5e-6; hi("Tach to ESP32", V - t * LEAK, .75 * V); lo("Tach to ESP32 (fan pulls to 0.4V)", .4 + LEAK * res("TACH_IN", "TACH_CLAMP") + .01, .25 * V)      # clamp diode leakage when hot, datasheet highest
hi("Button released", V - 13.3e3 * 1e-6, .75 * V); lo("Button pressed", .05, .25 * V); hi("Small MOSFET gates (BSS138, 1.5V largest threshold)", V, 2.75)
check("Fan speed output low level at a 4-wire fan's 5mA", .005 * (res("FAN_SENSE", "GND") + res("FAN_PWM_OUT", "FAN_DRAIN") + 10), "V", hi=.8)
rp = res("+3V3", "SDA"); check("Probe bus sink current", 3.4 / rp * 1e3, "mA", hi=3); check("Probe bus rise time, 100pF of tracks and pins", .8473 * rp * 100e-12 * 1e9, "ns", hi=1000, note="100kHz bus")
check("Screen bus sink current", (5.2 / res("PANEL_5V", "SDA_5V") + 3.4 / res("+3V3", "PANEL_SDA")) * 1e3, "mA", hi=3.1, note="PCF8574 is specified at 3 mA")
check("Pin 5 voltage reading at the ESP32, 13.5V", nv("BLW_V_ADC", 1), "V", hi=3.0); check("15V reading at the ESP32 at 21V", nv("VSW_SENSE", 1), "V", hi=3.0); check("Cable current reading, both fuses at their limits", (IB[2] + IS[2]) * .05, "V", hi=.256)
k, r, c = .45, res("+3V3", "WDT_RC"), 4.7e-6; print(f"info Heartbeat timer: {k * r * c:.2f}s nominal")
check("Heartbeat timer, shortest (capacitor -30%)", k * .9 * r * .99 * c * .7, "s", lo=.18, note="firmware beats at least every 0.10s"); check("Heartbeat timer, longest", .5 * 1.1 * r * 1.01 * c * 1.15, "s", hi=.6)

head("6. Probe reading accuracy, from the circuit alone")
import math
steinhart = lambda R: 1 / (1 / 298.15 + math.log(R / 1e5) / 4200) - 273.15        # 100k thermistor, typical barbecue probe, B assumed
def terr(T, dr=0, lsb=0):
    R = 1e5 * math.exp(4200 * (1 / (T + 273.15) - 1 / 298.15)); x = R / (R + 1e4); x2 = R / (R + 1e4 * (1 + dr)) + lsb; return steinhart(1e4 * x2 / (1 - x2)) - T
def load(T): R = 1e5 * math.exp(4200 * (1 / (T + 273.15) - 1 / 298.15)); return R / (R + 1e4) * (R * 1e4 / (R + 1e4) + 2.2e3) / 6e6
for T in (25, 60, 110, 200): check(f"Thermistor probe at {T}C: pull-up 0.1%, converter 3 steps, its 6M input", abs(terr(T, .001)) + abs(terr(T, 0, 3 * 1.25e-4 / 3.3)) + abs(terr(T, 0, -load(T))), "C", hi=1)
uv = 41e-6; g = 2 * res("TC_P", "TC_FP") / 710e3; print(f"info Thermocouple: the converter's 710k input makes it read {g:.2%} low. Fixed, so the firmware corrects it")
print(f"info Thermocouple: converter offset before calibration, up to {3 * 62.5e-6 / uv:.1f}C (TI: 3 steps of 62.5uV). The firmware must store a one-time zero with the socket shorted"); check("Thermocouple: offset left after that zero, one step plus drift over 40C", (7.8125e-6 + .005 * 62.5e-6 * 40) / uv, "C", hi=1); check("Thermocouple: gain error at 250C over the socket", 250 * (.0015 + g * .25), "C", hi=1.2, note="0.15% converter, 25% spread of the 710k assumed")
check("Thermocouple: open-probe detection current through 20 ohm of probe wire", 3.3 / 11e6 * 20 / uv, "C", hi=.3); check("Thermocouple: unplugged probe reads", 3.3 * 710e3 / (710e3 + 10e6 + 1e6) * 1e3, "mV", lo=60, note="type K never passes 55mV")
check("Socket temperature: thermistor 1%, pull-up 1%, ESP32 converter 10mV", (.01 + .01) / .044 + .010 / .026, "C", hi=1.2)
head("7. Converter control loops")
import numpy as np
# Current-mode model from TI's datasheet numbers: error amplifier 92uA/V, 12A/V from COMP to the switch. Not a bench measurement.
fr = np.logspace(2, 5.6, 1500); sj = 2j * np.pi * fr; par = lambda *z: 1 / sum(1 / x for x in z); one = np.ones_like(sj); part = lambda c, r: r + 1 / (sj * c)
def cap2(a, b): return next(farad(val[r]) for r in val if re.match(r"C\d", r) and {pins[r, "1"], pins[r, "2"]} == {a, b})
def loop(vo, io, k, bulkk, esr, cer, gps, gea):
    amp = gea * par(8.7e6 * one, res("COMP" + k, "COMPX" + k) + 1 / (sj * cap2("COMPX" + k, "GND")), 1 / (sj * cap2("COMP" + k, "GND"))); wn = np.pi * 570e3
    T = FBR[k] * amp * gps * par(vo / io * one, part(cer, .003), *[part(330e-6 * bulkk, .043 * esr)] * 2) / (1 + sj / (wn * .6) + (sj / wn) ** 2)
    g = 20 * np.log10(abs(T)); p = np.degrees(np.unwrap(np.angle(T))); i = np.where((g[:-1] > 0) & (g[1:] <= 0))[0]; j = np.where((p[:-1] > -180) & (p[1:] <= -180))[0]
    return fr[i[-1]] / 1e3, min(180 + p[i]), -g[j[0]] if len(j) else 99
def under(*r): return 1 / sum(1 / x for x in r)
# share of the output that reaches the feedback pin. On the blower, C17 holds the middle of the PWM resistors still, so R18 counts as going to ground
FBR = {k: b / (a + b) for k, a, b in (("5", res("5V_RAW", "FB5"), res("FB5", "GND")), ("B", res("BLW_RAW", "FBB"), under(res("FBB", "GND"), res("VSET_FILT", "FBB"))))}
for k, what, vs, cers, ios in (("5", "5V converter", (5.2,), (20e-6, 40e-6), (.05, .7, 2.3)), ("B", "Blower converter", (4.8, 8, 11.43), (12e-6, 35e-6), (.02, .5, 1.68))):
    q = [loop(v, i, k, b, e, c, 12 * a, 92e-6 * g) for v in vs for i in ios for b, e in ((1, 1), (.8, 1), (1.2, .7), (.6, 4), (.5, 8)) for c in cers for a in (.75, 1, 1.25) for g in (.75, 1.25)]
    check(f"{what}: phase margin, new to worn-out capacitors, all loads", min(x[1] for x in q), "deg", lo=50); check(f"{what}: gain margin", min(x[2] for x in q), "dB", lo=10); check(f"{what}: slowest bandwidth", min(x[0] for x in q), "kHz", lo=.4); check(f"{what}: fastest bandwidth", max(x[0] for x in q), "kHz", hi=57, note="a tenth of the switching frequency")
print(f"\n{len(bad)} calculated checks outside the limit" + "".join("\n  " + b for b in bad))
