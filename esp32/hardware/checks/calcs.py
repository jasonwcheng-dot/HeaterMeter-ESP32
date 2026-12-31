#!/usr/bin/env python3
"""Calculated checks for the daughter board: power budget, stress on every part, heat, logic levels, power-up.
Reads the parts and connections from make_schematic.py, so it follows the schematic. Run: python3 calcs.py
Chip numbers are datasheet limits unless a line says "assumed"."""
import os, sys, re
sys.dont_write_bytecode = True; HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE + "/../kicad/tools")
from make_schematic import D
bad, watch = [], []
AMB = 65                                  # air inside the case, C: the ESP32 module's own limit
pins = {(r, p): n for n, ps in D.want.items() for r, p in ps}
val = {r: v[1] for r, v in D.parts.items()}
def ohm(s): m = re.match(r"([\d.]+)([kM]?)", s); return float(m[1]) * {"": 1, "k": 1e3, "M": 1e6}[m[2]]
def on(a, b): return [r for r in val if {pins.get((r, "1")), pins.get((r, "2"))} == {a, b}]
def res(a, b): r = [x for x in on(a, b) if x[0] == "R"]; assert len(r) == 1, (a, b, r); return ohm(val[r[0]])
def par(*r): return 1 / sum(1 / x for x in r)
def head(t): print("\n" + t + "\n" + "-" * len(t))
def check(what, v, unit, lo=None, hi=None, note=""):
    ok = (lo is None or v >= lo) and (hi is None or v <= hi); (ok or bad.append(what))
    print(f"{'ok  ' if ok else 'FAIL'} {what:66s} {v:8.3f} {unit:4s} {'' if lo is None else f'min {lo:g} '}{'' if hi is None else f'max {hi:g}'} {note}")

head("1. Voltages set by resistors, worst case")
def spread(f, *rs, tol):      # largest and smallest over all tolerance corners
    from itertools import product
    v = [f(*[r * (1 + s * t) for r, s, t in zip(rs, c, tol)]) for c in product((-1, 1), repeat=len(rs))]; return min(v), max(v)
t, b = res("5V_RAW", "FB5"), res("FB5", "GND"); a = [spread(lambda x, y: vf * (1 + x / y) + 50e-9 * x, t, b, tol=(.01, .01)) for vf in (.985, 1.015)]; v5 = (a[0][0], a[1][1])
check("5V_RAW lowest", v5[0], "V", lo=4.75); check("5V_RAW highest", v5[1], "V", hi=5.25)
def ovp(rail, node, tol):
    t, b = res(rail, node), res(node, "GND"); return [spread(lambda x, y: th * (1 + x / y) + s * 1e-7 * x, t, b, tol=(tol, tol))[i] for th, s, i in ((.97, -1, 0), (1.01, 1, 1), (.90, -1, 0), (.94, 1, 1))]
o5 = ovp("5V_RAW", "OVP5", .01); check("5V fuse: gap from highest output to lowest overvoltage trip", o5[0] - v5[1], "V", lo=.3); check("5V fuse: highest trip", o5[1], "V", hi=6.5)
t, b, s = res("BLW_RAW", "FBB"), res("FBB", "GND"), res("BLW_VSET", "VSET_FILT") + res("VSET_FILT", "FBB")
vb = lambda p, vf: spread(lambda x, y, z: vf + x * (vf / y + (vf - p) / z), t, b, s, tol=(.001,) * 3)
top, bot = vb(0, 1.02)[1], (vb(3.4, .985)[0], vb(3.2, 1.015)[1])
check("Blower supply highest, PWM pin at 0V", top, "V", lo=11.6, hi=12.2); check("Blower supply lowest, PWM pin at 3.3V", bot[0], "V", lo=3.0, note="the blower fuse needs 2.7V"); check("Blower supply lowest setting can reach at least", bot[1], "V", hi=5.0, note="blowers are specified down to 5V")
check("Blower supply highest if the PWM pin floats", spread(lambda x, y: 1.015 * (1 + x / y), t, b, tol=(.001, .001))[1], "V", hi=11.0)
ob = ovp("BLW_RAW", "OVPB", .001); check("Blower fuse: gap from highest output to lowest overvoltage trip", ob[0] - top, "V", lo=.35, note="switching off 1.5A is estimated to add 0.2V or less"); check("Blower fuse: highest trip", ob[1], "V", hi=13.2, note="overshoot simulated in sims.py")
print(f"info After an overvoltage trip the blower fuse reconnects below {ob[2]:.2f} to {ob[3]:.2f}V")
t, b = res("VSW", "BLW_UVLO"), res("BLW_UVLO", "GND"); u = [spread(lambda x, y: th * (1 + x / y), t, b, tol=(.001, .001)) for th in (1.263 * .95 * .68, 1.263 * .95, 1.263 * 1.05)]
check("Blower converter starts below the lowest 15V supply (14.25V)", u[2][1], "V", hi=14.1); check("Blower converter does not start on a 12V charger (12.6V)", u[1][0], "V", lo=12.6, note="U1 also refuses under 15V")
print(f"info Once running, the blower converter keeps going down to {u[0][0]:.1f}V at the lowest")
g = 1 - res("VIN5_GATE", "GND") / (res("VIN5_GATE", "GND") + res("VBUS", "VIN5_GATE"))
check("Q1 gate drive at the lowest USB voltage (4.4V)", 4.4 * g, "V", lo=2.8); check("Q1 gate drive if a charger sent 20V", 21 * g, "V", hi=20)
ilim = lambda net: tuple(89 / (res(net, "GND") / 1e3) * k for k in (.91, 1.0, 1.07))
IB, IS, I5 = ilim("ILIMB"), ilim("ILIMS"), ilim("ILIM5")
check("Blower current limit, lowest", IB[0], "A", lo=1.5); check("5V fuse limit, lowest", I5[0], "A", lo=.85)

head("2. Power budget")
P33 = dict(typ=.13, peak=.42)              # ESP32 module with Wi-Fi: average assumed, peak = 340mA radio + 30mA board + margin
rows = [("ESP32 board, probes, logic (3.3V)", P33["typ"], P33["peak"]), ("Screen and buzzer", .06, .30), ("5V logic", .005, .02)]
i5 = [sum(r[k] for r in rows) for k in (1, 2)]
for r in rows: print(f"     {r[0]:44s} {r[1] * 1e3:6.0f} mA typical {r[2] * 1e3:6.0f} mA peak")
check("+5V rail peak load against the 5V fuse's lowest limit", i5[1], "A", hi=I5[0])
def uin(vin, i, vo=5.02, eff=.88): return i * vo / eff / vin
check("Input current from a 5V source, average", uin(4.75, i5[0]), "A", hi=.5, note="plain USB port allows 0.5A")
print(f"info Input current from a 5V source at peak: {uin(4.75, i5[1]):.2f} A, so a plain 0.5A port can brown out when the screen backlight and Wi-Fi peak together")
r_path = .15 + .03 + 2 * .02 + .045       # cable, fuse, connector, Q1
vlow = 4.75 - uin(4.75, i5[1]) * r_path - .0; v5r = .98 * vlow - i5[1] * (.082 + .030); v5l = v5r - i5[1] * .064
check("+5V rail at peak load from a weak 4.75V source", v5l, "V", lo=3.3 + .61, note="3.3V regulator needs up to 0.61V of headroom"); check("5V_RAW there, against the 5V fuse's turn-off point", v5r, "V", lo=.94 * (1 + 29.4 / 10))
def total(blow_a, servo_a, i5v): return top * blow_a / .93 + 5.02 * (servo_a + i5v) / .88
for name, p in (("typical blower 0.5A, no servo", total(.5, 0, i5[0])), ("full 1.5A blower, no servo", total(1.5, 0, i5[0])), ("full 1.5A blower, 3.3V and screen peaks", total(1.5, 0, i5[1]))): check(f"15V input power: {name}", p, "W", hi=30, note=f"{p / 15:.2f} A")
p = total(1.5, IS[2], i5[1]); check("  the same, against U2's lowest operating voltage", v5l, "V", lo=4.2, note="4.5V is recommended, so USB data may drop out in this case")
q = total(IB[2], IS[2], i5[1]); print(f"info Blower at its fuse limit + stalled servo + every peak: {q:.1f} W. A 30W charger would shut off")
print(f"info Blower 1.5A + stalled servo + every peak: {p:.1f} W, {p / 15:.2f} A of a 30W charger. The firmware must not move the servo at full blower power.")
check("5V converter total load", IS[2] + I5[2], "A", hi=3.0); check("Capacitance on USB at plug-in (nominal +10%)", 1.1 * (1 + 4.7), "uF", lo=1, hi=10)
cap = {r: v for r, v in val.items() if r[0] == "C"}
def farads(net): return sum(float(re.match(r"[\d.]+", v)[0]) * {"u": 1, "n": 1e-3, "p": 1e-6}[re.match(r"[\d.]+(.)", v)[1]] for r, v in cap.items() if {pins[r, "1"], pins[r, "2"]} == {net, "GND"})
check("  same, added up from the schematic", 1.1 * farads("VBUS"), "uF", lo=1, hi=10); check("Capacitance after 15V is agreed (47uF at +20%)", 1.1 * (farads("VBUS") + farads("VIN5") + farads("VSW") - 47) + 1.2 * 47, "uF", hi=100); check("5V converter input capacitance", farads("VIN5"), "uF", lo=10)

head("3. Voltage and power in every resistor and capacitor")
# highest voltage each net can reach, normal and with one fault. Anything unlisted is a signal of 3.4V or less
N = dict(GND=(0, 0), VBUS=(15.75, 22), VBUS_CONN=(15.75, 22), VIN5=(15.75, 22), VIN5_GATE=(15.75, 22), VSW=(15.75, 22), PD_DRAIN=(15.75, 22), CC1=(3.4, 22), CC2=(3.4, 22), USB_CONN_P=(3.4, 22), USB_CONN_N=(3.4, 22), SW5=(15.75, 22), SWB=(15.75, 22), VCC5=(5.3, 5.3), VCCB=(5.3, 5.3),
    **{"5V_RAW": (5.25, 17.2), "+5V": (5.25, 6.5), "PANEL_5V": (5.25, 6.5), "SDA_5V": (5.25, 6.5), "SCL_5V": (5.25, 6.5), "BUZZER_N": (5.25, 6.5), "BLOWER+": (12.2, 13.5), "FAN_PWM_OUT": (5.25, 13.5)}, BLW_RAW=(12.2, 17.2), SERVO_5V=(5.25, 13.5), SERVO_OUT=(5.25, 13.5), SERVO_CLAMP=(5.5, 5.9), SERVO_BUF=(5.25, 5.5), TACH_IN=(3.4, 13.5), RJ45_SPARE=(0, 13.5), FAN_SENSE=(.7, .8), CABLE_IMON=(2.6, 5.0), FB5=(1.02, 3.2), FBB=(1.02, 1.35))
nv = lambda n, k: N.get(n, (3.4, 3.6))[k]
for d, hi, lo in (("VSW_SENSE", "VSW", "GND"), ("BLW_UVLO", "VSW", "GND"), ("OVPB", "BLW_RAW", "GND"), ("OVP5", "5V_RAW", "GND"), ("UVLO5", "5V_RAW", "GND"), ("OVPS", "5V_RAW", "GND"), ("BLW_V_ADC", "BLOWER+", "GND"), ("VIN5_GATE", "VBUS", "GND")):
    x, y = res(hi, d), res(d, lo); N[d] = tuple(nv(hi, k) * y / (x + y) for k in (0, 1))
DIV = {"VIN5_GATE", "VSW_SENSE", "BLW_UVLO", "OVPB", "OVP5", "UVLO5", "OVPS", "BLW_V_ADC", "FB5", "FBB"}
# a capacitor or resistor between a rail and its own divider sees only the difference
def across(a, b, k):
    if a in DIV and b != "GND": a, b = b, a
    return abs(nv(a, k) - nv(b, k)) if b in DIV else max(nv(a, k), nv(b, k))
SPECIAL = {frozenset(("SERVO_CLAMP", "SERVO_OUT")): (5.25, 13.5 - .3), frozenset(("SERVO_BUF", "SERVO_CLAMP")): (.6, 1.25), frozenset(("BOOT5", "SW5")): (5.5, 5.5), frozenset(("BOOTB", "SWB")): (5.5, 5.5)}
wR, wC = [], []
for r, v in val.items():
    if r[0] not in "RC" or v.startswith("0R"): continue
    a, b = pins[r, "1"], pins[r, "2"]; x = SPECIAL.get(frozenset((a, b))) or tuple(across(a, b, k) for k in (0, 1))
    if r[0] == "R":
        rate = .5 if "0.5W" in v else .1; hot = rate * (1 - max(0, AMB + 10 - 70) / 85)
        wR.append((x[1] ** 2 / ohm(v) / hot, r, v, a, b, x[0] ** 2 / ohm(v), x[1] ** 2 / ohm(v), hot, x[1] / (200 if rate == .5 else 75)))
    else: vr = float(re.search(r"(\d+)V", v)[1]); wC.append((x[0] / vr, x[1] / vr, r, v, a, b, x[0], x[1]))
print("Resistors: rated 0.1W (0603) or 0.5W (1206), reduced for 75C. Worst eight of", len(wR))
for u, r, v, a, b, p0, p1, hot, vu in sorted(wR, reverse=True)[:8]: check(f"{r} {v}, {a} to {b}: fault power", p1 * 1e3, "mW", hi=.7 * hot * 1e3, note=f"normal {p0 * 1e3:.1f} mW")
check("Highest resistor voltage as a share of its rating", max(w[8] for w in wR), "", hi=.6)
print("Capacitors: normal voltage under 55% of rating, one-fault voltage under 80%. Worst eight of", len(wC))
for u0, u1, r, v, a, b, x0, x1 in sorted(wC, reverse=True)[:8]: check(f"{r} {v}, {a} to {b}", u0 * 100, "%", hi=55, note=f"{x0:.1f} V normal")
u = max(wC, key=lambda w: w[1]); check(f"Highest one-fault voltage: {u[2]} {u[3]}, {u[4]}", u[1] * 100, "%", hi=80, note=f"{u[7]:.1f} V")

head("4. Heat in every part that dissipates more than 10 mW, at 65C inside the case")
def buck(vin, vo, i, f=.46e6, tsw=20e-9): d = min(vo / vin, .98); return i * i * (d * .082 + (1 - d) * .045) + .5 * vin * i * tsw * f + vin * .008   # hot switch resistance; 20ns edges and 8mA gate drive assumed
T5 = I5[2] + IS[2]; ib = 1.5
H = [ # ref, what, highest continuous W, worst fault or peak W, C/W, max C, source of C/W
 ("U1", "15V switch and controller", .029 * 2 ** 2 + 15 * .006, .029 * 3 ** 2 + 15 * .006, 57.4, 125, "TI"),
 ("U3", "5V converter (LM61430-Q1)", buck(15, 5.02, .75), buck(15, 5.02, T5), 58.7, 150, "TI, JEDEC board"),
 ("U5", "Blower converter (LM61430-Q1)", buck(15, 12, 1.5), buck(15, 12, IB[2]), 58.7, 150, "TI, JEDEC board"),
 ("U4", "5V fuse", .064 * .75 ** 2 + .001, .064 * I5[2] ** 2 + .001, 38.1, 125, "TI"),
 ("U6", "Blower fuse", .064 * 1.5 ** 2 + .003, .064 * IB[2] ** 2 + .003, 38.1, 125, "TI"),
 ("U11", "Servo fuse", .064 * .3 ** 2 + .001, .064 * IS[2] ** 2 + .001, 38.1, 125, "TI"),
 ("Q1", "Input soft-start transistor", .045 * 1.6 * .9 ** 2, .045 * 1.6 * 1.6 ** 2, 155, 150, "Diodes, smallest pads"),
 ("L1", "5V inductor", .02982 * 1.4 * .75 ** 2 + .1, .02982 * 1.4 * T5 ** 2 + .15, 27, 125, "from Coilcraft's 40C rise at 7A; core loss assumed"),
 ("L2", "Blower inductor", .04375 * 1.4 * 1.5 ** 2 + .15, .04375 * 1.4 * IB[2] ** 2 + .15, 25, 125, "from Coilcraft's 40C rise at 6A; core loss assumed"),
 ("F1", "Input fuse", .025 * 1.6 ** 2, .025 * 2.4 ** 2, 150, 125, "assumed"),
 ("U11 fault", "Servo stalled hard, pin 3 pulled down to 2V", .064 * .3 ** 2, (5.18 - 2) * IS[1], 38.1, 125, "TI. Shuts itself off"),
 ("U6 fault", "Blower overload, pin 5 pulled down to 6V", .064 * 1.5 ** 2, (11.94 - 6) * IB[1], 38.1, 125, "TI. Shuts itself off"),
 ("U17 fault", "Screen cable shorted", .01, 5.18 * .397, 182.6, 125, "TI. Shuts itself off and retries"),
 ("U16 regulator", "3.3V regulator on the ESP32 board, normal Wi-Fi", 1.72 * P33["typ"], 1.88 * .20, 117, 125, "SG Micro"),
 ("  same", "  radio transmitting nonstop (test mode only)", 1.72 * .34, 1.72 * .37, 117, 125, "SG Micro"),
 ("Q2", "Fan speed output, cable shorted to 12V", .005 * .45, .75 / res("FAN_SENSE", "GND") * 12.8, 350, 150, "Diodes"),
 ("R55", "Servo signal resistor, cable shorted to 12V", .001, 13.2 ** 2 / 1e3, 150, 155, "assumed, 1206"),
 ("U17", "Screen power switch", .135 * .06 ** 2, .135 * .4 ** 2 + .001, 182.6, 125, "assumed"),
 ("D2/D5/D9", "Clamp diodes, leakage only", .012, .105, 95, 125, "Diodes; 7mA of leakage at 85C estimated"),
 ("D4/D8/D1", "Surge clamps, leakage only", .0001, .002, 100, 150, "assumed"),
 ("U2,U7-U10,U12-U15", "Logic, converters, amplifier (each)", .001, .003, 230, 125, "assumed, smallest package"),
]
print(f"{'part':18s} {'':46s} {'steady':>7s} {'worst':>7s} {'temp':>5s} {'max':>4s} {'used':>5s}")
heat = []
for ref, what, p0, p1, th, tm, src in H:
    tj = AMB + p1 * th; use = p1 * th / (tm - AMB); tj = min(tj, 160) if "fault" in ref else tj; f = "OVER" if use > 1 else "NEAR MAX" if use > .8 else "WATCH" if use > .5 else "ok"
    heat.append((ref, what, p0, p1, th, tj, tm, use, f, src)); print(f"{ref:18s} {what:46s} {p0:6.2f}W {p1:6.2f}W {tj:4.0f}C {tm:3.0f}C {use:5.0%} {f:9s} {th} C/W, {src}")
print("fault rows: the chip switches itself off near 160C, so the temperature stops there")
print("steady = highest continuous load (1.5A blower, no servo). worst = fault or short peak; temp and used are for the worst case")
print("used = share of the allowed temperature rise. WATCH over 50%, NEAR MAX over 80%, OVER above 100%")
print(f"info RJ45 contact: {ib:.1f}A of 1.5A rated at full blower power. AT MAX, and likely over in 65C air: ratings are given near room temperature")
check("Fan speed output low level at a 4-wire fan's 5mA", .005 * (res("FAN_SENSE", "GND") + 6), "V", hi=.8)
check("Fan speed output limit when hot, against the 5mA a fan can need", .5 / res("FAN_SENSE", "GND") * 1e3, "mA", lo=5)
print(f"info RJ45 pin 4 with an old damper: up to {IB[2] + IS[2]:.1f}A if the blower draws just under its limit while the servo is stalled")
print(f"info Fuse F1: {30 / 14.25:.1f}A at 30W. 5A x 75% x 0.9 for heat = 3.4A usable, {30 / 14.25 / 3.375:.0%}")

head("5. Signal levels between chips (3.3V rail at its low end, 3.2V)")
V = 3.2
def hi(what, voh, vih): check(what + ": high", voh - vih, "V", lo=.2, note=f"{voh:.2f} V sent, {vih:.2f} V needed")
def lo(what, vol, vil): check(what + ": low", vil - vol, "V", lo=.2, note=f"{vol:.2f} V sent, {vil:.2f} V allowed")
drv = lambda i: V - i * 66          # ESP32 pin: 40mA at a 0.66V drop, so about 17 ohm; four times that to be safe
hi("Heartbeat to watchdog (10k load)", drv(V / 1e4), .8 * V); hi("Heartbeat to flip-flop", drv(V / 1e4), 2.0); hi("Enables to AND gates", drv(V / 1e4), 2.0)
lo("ESP32 outputs to logic", .1 * V, .8); lo("Heartbeat to watchdog", .02, .3 * V)
hi("Watchdog clear to flip-flop", V - res("+3V3", "WDT_CLR") * 2e-6, 2.0); lo("Watchdog clear to flip-flop", .4, .8)
for n, r in (("Blower", res("BLW_ON", "GND")), ("Servo", res("SERVO_ON", "GND"))): hi(f"{n} on to electronic fuse", V - .1 - V / r * 50, 1.01); lo(f"{n} on to electronic fuse", .1, .90)
hi("Servo signal into the 5V buffer", drv(V / 1e4), 2.0); hi("Servo signal out, 5V servo input (assumed 3.0V)", 4.4, 3.0)
f = res("+3V3", "SERVO_FLT"); s = res("SERVO_FLT", "SERVO_FAULT"); hi("Servo fault to ESP32", V - (f + s) * 1e-6, .75 * V); lo("Servo fault to ESP32", .1, .25 * V)
hi("Blower fault to ESP32", V - 1e4 * 1e-6, .75 * V); lo("Blower fault to ESP32", .1, .25 * V); check("Current if GPIO18 pulses high during power-up into the fault pin", 3.3 / s * 1e3, "mA", hi=10)
t = res("TACH_IN", "TACH_CLAMP") + res("+3V3", "TACH_IN"); hi("Tach to ESP32", V - t * .5e-6, .75 * V); lo("Tach to ESP32 (fan pulls to 0.4V)", .45, .25 * V)
hi("Button released", V - 13.3e3 * 1e-6 - V * 3.3 / 200, .75 * V); lo("Button pressed", .05, .25 * V)
check("Water resistance across a button that still reads as released", 3.3e3 * 3, "ohm", hi=1e4)
rp = res("+3V3", "SDA"); check("Probe I2C sink current", V / rp * 1e3, "mA", hi=3); check("Probe I2C rise time at 100pF", .847 * rp * 1e-10 * 1e9, "ns", hi=300)
check("Screen I2C sink current, with 4.7k on the screen board too", (5.25 / res("PANEL_5V", "SDA_5V") + 5.25 / 4.7e3 + 3.4 / res("+3V3", "PANEL_SDA")) * 1e3, "mA", hi=3.1, note="PCF8574 is specified at 3 mA")
g = 57.23e-6 * res("CABLE_IMON", "GND"); check("Cable current reading at the ADC, both fuses at their limits", (IB[2] + IS[2]) * g + .8e-6 * 2 * 15e3, "V", hi=3.0)
check("Pin 5 voltage reading at the ADC, 13.5V", nv("BLW_V_ADC", 1), "V", hi=3.2); check("15V reading at the ESP32 at 20V +5%", 21 * 10 / 72, "V", hi=3.0)
al = [res("LDO_3V3", f"ADCIN{i}") + res(f"ADCIN{i}", "GND") for i in range(1, 5)]; check("U1 setting resistors on its own 3.3V output", sum(3.4 / x for x in al) * 1e3, "mA", hi=5)
for i, (a, b) in enumerate(((.1425, .2372), (.2373, .3671), (.0723, .1425), (.0229, .0722)), 1):
    y, x = res(f"ADCIN{i}", "GND"), res("LDO_3V3", f"ADCIN{i}"); lk = 1e-6 * par(x, y) / 3.3; m, M = y / (x + y) * .998 - lk, y / (x + y) * 1.002 + lk
    check(f"U1 setting {i} is inside its window: distance to the nearest edge", min(m - a, b - M) * 100, "%", lo=.5)

check("Screen switch limit, lowest, against the 300mA screen budget", 25230 / 75 ** 1.016, "mA", lo=300)
head("6. Power-up, reset and lost-firmware behaviour (logic model, worst-case times)")
def simulate(v33, beat, blw, servo, wdt=.230, trst=.230, T=1.5, dt=.0005):
    """watchdog, flip-flop and AND gates against time. Inputs are functions of time"""
    q = False; prev = False; last = 0; low_until = None; good = None; log = []
    for i in range(int(T / dt)):
        t = i * dt; p = v33(t)
        if not p: q = False; good = None; low_until = None; prev = False; log.append((t, False, False, False)); continue
        if good is None: good = t; low_until = t + trst; last = low_until
        h = beat(t); edge = h and not prev; fall = prev and not h; prev = h
        clr = t < low_until
        if not clr:
            if fall: last = t
            if t - last > wdt: low_until = t + trst; last = low_until; clr = True
        if clr: q = False
        elif edge: q = True
        log.append((t, q, q and blw(t), q and servo(t)))
    return log
always = lambda t: True; never = lambda t: False; sq = lambda t: (t % .1) < .05
def expect(what, log, want): ok = want(log); (ok or bad.append(what)); print(f"{'ok  ' if ok else 'FAIL'} {what}")
last_on = lambda L: max([t for t, q, b, s in L if b or s], default=0)
expect("Power-up with every ESP32 pin high by mistake, no pulses: stays off", simulate(always, always, always, always), lambda L: not any(b or s for _, _, b, s in L))
expect("Power-up with normal pulses but enables low: stays off", simulate(always, sq, never, never), lambda L: not any(b or s for _, _, b, s in L))
expect("Normal running: on, and no cutouts", simulate(always, sq, always, always, wdt=.170), lambda L: all(b for t, _, b, _ in L if t > .5))
for stuck in (always, never): expect(f"Pulses stop at 1.0s with the pin stuck {'high' if stuck is always else 'low'}: off within 0.25s", simulate(always, lambda t, s=stuck: sq(t) if t < 1 else s(t), always, always, T=2.5), lambda L: 1 <= last_on(L) + .06 and last_on(L) <= 1.25)
expect("ESP32 resets at 1.0s (enables fall): off at once", simulate(always, lambda t: t < 1 and sq(t), lambda t: t < 1, lambda t: t < 1), lambda L: last_on(L) <= 1.001)
expect("3.3V rail lost at 1.0s: off at once", simulate(lambda t: t < 1, sq, always, always), lambda L: last_on(L) <= 1.001)
L = simulate(always, lambda t: sq(t) if t < 1 or t > 1.6 else False, always, always, T=2.5); expect("Pulses stop, then return with the enables still high: restarts (firmware must drop the enables first)", L, lambda L: last_on(L) > 1.6)
seq = [("USB attached, VBUS 5V", 0), ("Q1 on, 5V converter input charged", 1.5), ("5V_RAW up (converter soft start, longest)", 1.5 + 7), ("+5V up (5V fuse ramp)", 8.5 + 8.3e4 * 5 * 10e-9 * 1e3)]
seq += [("+3.3V up, ESP32 boots", seq[-1][1] + 1), ("Watchdog lets go (longest)", seq[-1][1] + 1 + 230)]
for a, b in seq: print(f"     {b:6.1f} ms  {a}")
print("     15V is agreed with the charger in parallel with this, usually within a second. The blower stays off until the firmware enables it.")
print(f"\n{len(bad)} calculated checks outside the limit" + "".join("\n  " + b for b in bad))
