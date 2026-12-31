#!/usr/bin/env python3
"""SPICE checks for the daughter board. Needs ngspice and numpy. Run: python3 sims.py
The chips have no SPICE model that ngspice can use, so each one is replaced by a simple stand-in built from
its datasheet numbers (switch resistance, trip point, delay). Passive parts, diodes and MOSFETs are modelled.
"Failures" at the end counts results outside their limit."""
import subprocess, sys, tempfile, os
import numpy as np
from concurrent.futures import ThreadPoolExecutor
DIODES = """
.model DSCH D(IS=5u N=1.05 RS=0.05 CJO=200p BV=40 IBV=1m)
.model DBAT D(IS=0.2u N=1.05 RS=5 CJO=10p BV=30 IBV=10u)
.model DTVS13 D(IS=1n N=1.1 RS=0.21 CJO=1n BV=15.1 IBV=1m)
"""
fails, rows = [], []
def run(deck, vecs):
    """returns {name: array}, with "t" for time"""
    with tempfile.TemporaryDirectory() as d:
        body = "* x\n" + deck + f"\n.control\nset filetype=ascii\nset wr_singlescale\nset wr_vecnames\noption numdgt=9\nrun\nwrdata {d}/o {' '.join(vecs)}\nquit\n.endc\n.end\n"
        open(f"{d}/c.cir", "w").write(body)
        p = subprocess.run(["ngspice", "-b", f"{d}/c.cir"], capture_output=True, text=True, timeout=300)
        if not os.path.exists(f"{d}/o"): sys.exit(deck + p.stdout[-3000:] + p.stderr[-3000:])
        a = np.loadtxt(f"{d}/o", skiprows=1)
    return dict(zip(["t"] + vecs, a.T))
def row(test, case, value, unit, lo=None, hi=None):
    ok = (lo is None or value >= lo) and (hi is None or value <= hi)
    rows.append((test, case, value, unit, lo, hi, ok))
    if not ok: fails.append((test, case))
    lim = " to ".join(str(v) for v in (lo, hi) if v is not None)
    print(f"{'ok  ' if ok else 'FAIL'} {test:34s} {case:58s} {value:9.3f} {unit:4s} limit {'min ' if hi is None else 'max ' if lo is None else ''}{lim}" if lim else f"info {test:34s} {case:58s} {value:9.3f} {unit}")

# ------------------------------------------------ 1. 5V converter input: switching ripple and cable damping
def ripple(vin, cin, iout, title, old):
    """converter input current as a 400kHz chopped 5V load, behind a 1uH 0.15 ohm cable"""
    d = min(5.02 / vin, .98); T = 2.5e-6
    front = "Rf vb vi 1m\n" if old else f"Rf vb vi 40m\nCb vb 0 {cin[1]}\n"
    r = run(f"V1 s 0 {vin}\nR1 s a 0.15\nL1 a vb 1u IC={iout * d}\n{front}C1 vi x {cin[0]} IC={vin - .15 * iout * d}\nR3 x 0 3m\nI1 vi 0 PULSE(0 {iout} 0 20n 20n {d * T} {T})\n.tran 20n 600u 400u 20n UIC", ["v(vi)"])
    v = r["v(vi)"]; row("5V converter input ripple", title, (v.max() - v.min()) * 1e3, "mVpp", hi=vin * 1000 * .05)
ripple(15, ("3.8u",), 2.1, "old design, 15V in, 2.1A out", True)
ripple(15, ("14u", "3.5u"), 2.1, "new design, 15V in, 2.1A out", False)
ripple(5.2, ("18u", "5u"), 1.1, "new design, 5.2V in, 1.1A out", False)
def attach(vto, old, title):
    """live 5V cable plugged in, then the converter starts drawing a constant 6.5W"""
    k = 1 / (.030 * (4.5 - 1.3))   # fits the datasheet on-resistance, and gives the 17A/V slope at 3A within a factor of 2
    front = "Rf vb vi 1m" if old else f"""M1 vi g vb vb PF W=1 L=1
.model PF PMOS(LEVEL=1 VTO={vto} KP={k} RD=5m)
D1 vi vb DBODY
.model DBODY D(IS=1n RS=10m)
R1 vb g 100k
R2 g 0 22k
C1 vb g 220n
C2 g vi 10.1n
C3 vb g 1.5n
C4 vi 0 18u"""
    r = run(f"{DIODES}V1 s 0 PWL(0 0 1u 5)\nR0 s a 0.15\nL0 a vb 1u\nC0 vb 0 {'6.7u' if old else '5.2u'}\nRb vb 0 10k\n{front}\nB1 vi 0 I = (V(vi) > 3.6 ? 1 : 0) * min(max((time-3m)/4m,0),1) * 6.5 / max(V(vi),3.6)\n.tran 0.5u 16m 0 0.5u", ["v(vi)", "v(vb)", "i(l0)"])
    t, i = r["t"], r["i(l0)"]; q = np.trapezoid(np.where(t < 2.9e-3, i, 0), t) * 1e6; late = t > 1e-4
    row("Plug-in at 5V", title + ": charge taken before 30us", np.trapezoid(np.where(t < 3e-5, i, 0), t) * 1e6, "uC", hi=50)
    row("Plug-in at 5V", title + ": peak current after the first 0.1ms", i[late & (t < 2.9e-3)].max(), "A", hi=None if old else .5)
    row("Plug-in at 5V", title + ": lowest input at full load", r["v(vi)"][t > 6e-3].min(), "V", lo=4.0)
    e = r["v(vi)"][t > 13e-3]; row("Plug-in at 5V", title + ": input swing at steady full load", (e.max() - e.min()) * 1e3, "mV", hi=50)
attach(-1.3, True, "old design")
for v in (-.8, -1.3, -1.8): attach(v, False, f"new design, Q1 threshold {v}V")

# ------------------------------------------------ 2. converter switch fails short: how far do the outputs get?
def short(kind, start, load, trip, L, isat, cer, bulk, esr, off=3e-6):
    """The high-side switch joins input to inductor. The inductor saturates softly (30% down at isat).
    cer = ceramic capacitance left at voltage, bulk/esr = hybrid capacitor. The fuse opens "off" after the trip point:
    TI gives 2us typical, 3us is used. Source: 15.75V charger, 0.15 ohm 1uH cable, input capacitors"""
    front = "Cb vs y1 47u IC=15.75\nRb y1 0 60m\nCc vs 0 6u IC=15.75\nRs vs a 0.04" if kind == "blower" else "Cb vs y1 20u IC=15.75\nRb y1 0 3m\nCc vs 0 0.1u IC=15.75\nRs vs a 0.08"
    r = run(f"""{DIODES}
V1 s 0 15.75
R0 s s1 0.15
L0 s1 vs 1u IC={load * start / 15.75}
{front}
Rh a a1 0.041
B1 a1 raw I = V(x) + 0.17 * V(x)^3 / {isat}^2
B2 0 x I = V(a1, raw) / {L}
Cx x 0 1 IC={load}
C1 raw y2 {cer} IC={start}
R2 y2 0 2m
C3 raw y3 {bulk} IC={start}
R3 y3 0 {esr}
C2 out 0 {'1u' if kind == 'blower' else '40u'} IC={start}
I1 out 0 {load}
B0 0 lat I = V(raw) > {trip} ? 1u : 0
Cl lat 0 0.05p IC=0
Dl lat vc DCL
Vc vc 0 1.2
.model DCL D(IS=1f)
Rl lat 0 1G
Bd dl 0 V = V(lat) > 0.5 ? 1 : 0
Td dl 0 d2 0 Z0=50 TD={off}
Rt d2 0 50
S1 raw out d2 0 SWF
.model SWF SW(RON=100MEG ROFF=0.045 VT=0.5 VH=0.1)
.tran 20n 800u 0 20n UIC""", ["v(out)", "v(raw)"])
    return r["v(out)"].max(), r["v(raw)"].max()
trip = lambda top: 1.01 * (1 + top * 1.002 / 10) + top * 1e3 * 1e-7
def worst(kind, starts, loads, trip, L, isat, cers, bulk, esr, title, lim_out=None, lim_raw=None):
    a = list(ThreadPoolExecutor(os.cpu_count()).map(lambda q: short(kind, q[0], q[1], trip, L * q[3], isat, q[2], bulk, esr), [(s, i, c, k) for s in starts for i in loads for c in cers for k in (.8, 1.2)]))
    row("Converter switch fails short", title + ", after the fuse", max(x[0] for x in a), "V", hi=lim_out); row("Converter switch fails short", title + ", before the fuse", max(x[1] for x in a), "V", hi=lim_raw)
BS, BC = (4, 6, 8, 10, 11.94), ("26u", "44u", "66u")
worst("blower", BS, (0, 1.5), trip(121), 15e-6, 5.8, BC, "1p", 1, "blower, first design")
worst("blower", BS, (0, 1.5), trip(118), 15e-6, 5.8, BC, "160u", .015, "blower, new design", 13.5, 20)
row("Converter switch fails short", "blower, new design, after the fuse, if it takes 5us to open", max(ThreadPoolExecutor(os.cpu_count()).map(lambda q: short("blower", q[0], 0, trip(118), 15e-6 * q[1], 5.8, "26u", "160u", .015, 5e-6)[0], [(s, k) for s in BS for k in (.8, 1.2)])), "V", hi=13.5)
T5 = 1.01 * (1 + 49.9 * 1.02 / 10)
worst("logic", (4.87, 5.18), (.2, 2.4), T5, 10e-6, 7.6, ("44u", "75u"), "1p", 1, "5V, first design")
worst("logic", (4.87, 5.18), (.2, 2.4), T5, 10e-6, 7.6, ("44u", "75u"), "80u", .03, "5V, new design", 6.5, 20)

# ------------------------------------------------ 3. blower voltage control network
def vset(duty):
    r = run(f"""V1 p 0 PULSE(0 3.3 0 10n 10n {max(duty, 1e-3) * 50e-6} 50u)
R1 p f 2.21k
C1 f 0 1u IC={3.3 * duty * .5 + .5}
R2 f fb 2.21k
R3 fb 0 1.18k
R4 o fb 10k
B1 o 0 V = min(max(V(i), 0), 15)
B2 0 i I = (1 - V(fb)) * 60
C2 i 0 1m IC=8
.tran 1u 40m 0 1u UIC""", ["v(o)"]); s = r["v(o)"][r["t"] > 39e-3]; return s.mean(), s.max() - s.min()
for d, lo, hi in ((0, 11.5, 12.0), (.5, 7.8, 8.3), (1, 4.0, 4.5)):
    m, p = vset(d); row("Blower voltage setting", f"PWM duty {d:.0%}", m, "V", lo, hi); row("Blower voltage setting", f"PWM duty {d:.0%}, 20kHz ripple", p * 1e3, "mVpp", hi=100)

# ------------------------------------------------ 4. shorted damper cables. 12V arrives through 2m of cable
CABLE = "R1 b c 0.3\nL1 c d 1.4u\nS1 d {n} k 0 SW1\nVk k 0 PWL(0 0 1u 0 1.05u 1)\n.model SW1 SW(RON=0.03 ROFF=1G VT=0.5 VH=0.1)\n"
servo = lambda y: run(DIODES + "V1 b 0 13.3\n" + CABLE.format(n="p6") + f"R2 p6 k6 1k\nD1 k6 v5 DBAT\nD2 0 k6 DBAT\nR3 y k6 100\nV5 v5 0 5\nVy y 0 {y}\n.tran 5n 60u 0 5n", ["v(k6)", "v(p6)", "i(vy)"])
r = servo(5); row("Pin 5 to pin 6 (servo signal)", "clamp voltage, buffer high", r["v(k6)"].max(), "V", hi=5.5); r = servo(0)
row("Pin 5 to pin 6 (servo signal)", "steady power in the 1k resistor", (r["v(p6)"][-1] - r["v(k6)"][-1]) ** 2 / 1e3 * 1e3, "mW", hi=250)
row("Pin 5 to pin 6 (servo signal)", "current into the buffer output", abs(r["i(vy)"][-1]) * 1e3, "mA", hi=20)
r = run(DIODES + "V1 b 0 13.3\n" + CABLE.format(n="p7") + "R2 p7 tc 47k\nR4 v3 p7 10k\nD1 tc v3 DBAT\nD2 0 tc DBAT\nR3 tc g 1k\nC1 g 0 1n\nV3 v3 0 3.3\n.tran 5n 60u 0 5n", ["v(g)", "i(v3)"])
row("Pin 5 to pin 7 (tach)", "ESP32 pin, highest voltage", r["v(g)"].max(), "V", hi=3.6); row("Pin 5 to pin 7 (tach)", "current pushed into the 3.3V rail", r["i(v3)"][-1] * 1e3, "mA", hi=5)
# pin 5 to pin 3: 12V reaches the servo switch output, which stops reverse current about 1us after it starts
r = run(DIODES + """V1 b 0 13.3
""" + CABLE.format(n="s") + """C1 s x 30u IC=5
R2 x 0 3m
D1 s 0 DTVS13R
.model DTVS13R D(IS=1n N=1.1 RS=0.21 BV=100)
D2 0 s DTVS13
S2 s v5 q 0 SWO
.model SWO SW(RON=100MEG ROFF=0.045 VT=0.5 VH=0.1)
Bq q0 0 V = (V(s) - V(v5)) > 0.066 ? 1 : 0
Tq q0 0 q 0 Z0=50 TD=1u
Rq q 0 50
C5 v5 y 60u IC=5
R5 y 0 2m
.tran 10n 60u 0 10n UIC""", ["v(s)", "v(v5)", "i(l1)"])
row("Pin 5 to pin 3 (servo power)", "5V rail, highest voltage", r["v(v5)"].max(), "V", hi=5.5); row("Pin 5 to pin 3 (servo power)", "pin 3, highest voltage", r["v(s)"].max(), "V", hi=20)
# pin 5 to ground
r = run(DIODES + """C0 raw x 200u IC=12
R0 x 0 2m
V9 z 0 12
L9 z raw 15u IC=1.5
S1 raw out q 0 SWO
.model SWO SW(RON=100MEG ROFF=0.045 VT=0.5 VH=0.1)
Vs out out1 0
B1 cmp 0 V = V(raw)-V(out) > 0.149 ? 1u : 0
B2 0 lat I = V(cmp) > 0.5u ? 1u : 0
C9 lat 0 0.2p IC=0
R9 lat 0 1G
D9 lat vv DCL
Vvv vv 0 1.2
.model DCL D(IS=1f)
Bq q 0 V = V(lat) > 0.5 ? 1 : 0
C1 out1 0 1u IC=12
D1 0 out1 DSCH
D2 0 out1 DTVS13
R1 out1 c 0.15
L1 c d 0.7u IC=1.5
S2 d 0 k 0 SW1
R2 d 0 8
Vk k 0 PWL(0 0 1u 0 1.05u 1)
.model SW1 SW(RON=0.03 ROFF=1G VT=0.5 VH=0.1)
.tran 2n 30u 0 2n UIC""", ["v(out1)", "v(raw)", "i(l1)", "i(vs)"])
row("Pin 5 to ground", "peak current through the fuse", r["i(vs)"].max(), "A", hi=30); row("Pin 5 to ground", "pin 5, most negative voltage (chip limit is -0.3V)", r["v(out1)"].min(), "V"); row("Pin 5 to ground", "converter output, highest voltage", r["v(raw)"].max(), "V", hi=18)

# ------------------------------------------------ 5. 8kV contact ESD (IEC 61000-4-2 network) into protected pins
def esd(net, vec, title, unit, hi, scale=1):
    """IEC gun: 150pF/330 ohm plus 10pF/50 ohm hand capacitance. ESD2CAN24 as a 28V clamp with 0.7 ohm, 2nH of track"""
    r = run(f"""{DIODES}
C1 h 0 150p IC=8000
R1 h a 330
L1 a j 0.8u
C2 a2 0 10p IC=8000
R2 a2 b 200
L2 b j 60n
Lz j z 2n
D1 0 z DESD
.model DESD D(IS=1n RS=0.7 BV=28 IBV=1m CJO=5p)
D2 z 0 DESDF
.model DESDF D(IS=1f RS=0.7 BV=1000)
{net}
.tran 20p 1u 0 50p UIC""".replace("D2 z 0 DESDF\n", ""), ["v(j)", vec])
    row("ESD 8kV contact", title, np.abs(r[vec]).max() * scale, unit, hi=hi); return r["v(j)"].max()
j = esd("R3 j p 2.2k\nC3 p 0 100n IC=0", "v(p)", "probe jack: ADS1115 pin", "V", 3.6)
row("ESD 8kV contact", "voltage at the jack itself", j, "V")
esd("R3 j c 47k\nD3 c v DBAT\nD4 0 c DBAT\nV3 v 0 3.3\nR4 c p 1k\nC3 p 0 1n IC=0", "v(p)", "tach: ESP32 pin", "V", 3.6)
esd("R3 j c 1k\nD3 c v DBAT\nD4 0 c DBAT\nV3 v 0 5\nR4 c y 100\nD5 y v DINT\n.model DINT D(IS=1f)\nVs s 0 0\nB9 q 0 V = (V(c)-V(y))*10", "v(q)", "servo signal: current into the buffer", "mA", 20)
esd("R3 j p 10k\nC3 p 0 100n IC=0", "v(p)", "button: ESP32 pin", "V", 3.6)
esd("R3 j p 10k\nC3 p 0 1n IC=0", "v(p)", "thermocouple: AD8495 pin (survives to +25V)", "V", 25)

# ------------------------------------------------ 6. screen I2C edge speed through the level shifter
for c in ("50p", "100p", "200p"):
    r = run(f"M1 d g s s NM W=1 L=1\n.model NM NMOS(LEVEL=1 VTO=1.3 KP=0.25)\nVg g 0 3.3\nR1 g s 4.7k\nR2 v5 d 4.7k\nV5 v5 0 5\nC1 d 0 {c}\nC2 s 0 20p\nCg g s 50p\nS1 s 0 k 0 SM\n.model SM SW(RON=30 ROFF=1G VT=0.5 VH=0.1)\nVk k 0 PWL(0 1 10u 1 10.01u 0)\n.tran 5n 20u 0 5n", ["v(d)", "v(s)"])
    for v, top, n in (("v(d)", 5, "screen side"), ("v(s)", 3.3, "ESP32 side")):
        t, x = r["t"], r[v]; row("Screen I2C rise time (100kHz bus)", f"{n}, {c}F of cable", (t[np.argmax((x > .7 * top) & (t > 10e-6))] - t[np.argmax((x > .3 * top) & (t > 10e-6))]) * 1e9, "ns", hi=1000)
    row("Screen I2C low level (100kHz bus)", f"screen side, {c}F of cable", r["v(d)"][r["t"] < 9e-6][-1], "V", hi=.8)
print(f"\n{len(rows)} results, {len(fails)} outside the limit" + "".join(f"\n  {a}: {b}" for a, b in fails))
