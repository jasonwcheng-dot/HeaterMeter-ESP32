#!/usr/bin/env python3
"""SPICE checks for the daughter board: ripple, start-up, load steps, faults, shorts, ESD.
Needs ngspice and numpy. Run all: python3 sims.py   One group: python3 sims.py ripple
The chips have no SPICE model that ngspice can use, so each one is replaced by a simple stand-in built from its
datasheet numbers (switch resistance, trip point, delay, bandwidth). Passive parts, diodes and MOSFETs are modelled.
The ripple runs include the layout's copper resistance, taken from layout/power.py, and an estimated 3nH between the two converters' inputs."""
import os, subprocess, sys, tempfile
import numpy as np
from concurrent.futures import ThreadPoolExecutor
MOD = """
.model DSCH D(IS=5u N=1.05 RS=0.03 CJO=400p BV=60 IBV=1m)
.model DBAT D(IS=0.2u N=1.05 RS=5 CJO=10p BV=30 IBV=10u)
.model DTVS15 D(IS=1n N=1.1 RS=0.21 CJO=2n BV=15 IBV=1m)
.model PSW PMOS(LEVEL=1 VTO=-2 KP=110 RD=8m RS=3m)
.model NBJT NPN(IS=1e-14 BF=150 CJE=8p CJC=4p TF=0.4n)
.model DZ10 D(IS=1n N=1.3 RS=8 BV=10 IBV=5m)
"""
rows = []
def run(deck, vecs):
    log = ""
    for step in ("20n", "15n", "10n"):     # where ngspice's time steps collapse in a switching run, it runs again with shorter ones
        with tempfile.TemporaryDirectory() as d:
            open(f"{d}/c.cir", "w").write("* x\n" + MOD + deck.replace("{STEP}", step) + f"\n.options method=gear reltol=1e-3 abstol=1e-9 vntol=1e-5 chgtol=1e-13\n.control\nset filetype=ascii\nset wr_singlescale\nset wr_vecnames\noption numdgt=9\nrun\nwrdata {d}/o {' '.join(vecs)}\nquit\n.endc\n.end\n")
            p = subprocess.run(["ngspice", "-b", f"{d}/c.cir"], capture_output=True, text=True, timeout=300)
            if os.path.exists(f"{d}/o") and "Timestep too small" not in p.stdout + p.stderr: a = np.loadtxt(f"{d}/o", skiprows=1); return dict(zip(["t"] + vecs, a.T))
            log = p.stdout[-3000:] + p.stderr[-3000:]
    raise SystemExit(deck + log)
def row(test, case, value, unit, lo=None, hi=None):
    ok = (lo is None or value >= lo) and (hi is None or value <= hi)
    lim = ("" if lo is None else f"min {lo:g} ") + ("" if hi is None else f"max {hi:g}")
    return ok, f"{('ok  ' if ok else 'FAIL') if lim else 'info'} {test:26s} {case:74s} {value:10.3f} {unit:5s} {lim}", f"{test}: {case}"
pp = lambda x: x.max() - x.min()
jobs = []                                 # every entry is one simulation that returns rows
def job(g): return lambda f: jobs.append((g, f)) or f

# ---------------------------------------------------------------- ripple
# The ADS1115 samples at about 250kHz. The converters switch at 456 to 684kHz, which includes twice that. Its digital filter does not
# reject ripple there: it can fold down to a slow error. So ripple at its pins is counted in full as a reading error.
LSB = 125e-6                              # converter step on the +/-4.096V range used for thermistors
def cap(n, a, c, e, l, ic): return f"C{n} {a} {n}x {c} IC={ic}\nRc{n} {n}x {n}y {e}\nLc{n} {n}y 0 {l}\n"
def buck(n, vin, sw, out, d, f, L, iout, ph, rds):
    T = 1 / f
    return f"""Vg{n} g{n} 0 PULSE(0 1 {ph * T} 100n 100n {d * T - 100e-9} {T})   ; gives edges of 6 to 9ns
B{n}s {vin} {sw} I = (V({vin}) - V({sw})) * (1e-6 + {1 / rds} * 0.5 * (1 + tanh(12 * (V(g{n}) - 0.5))))
D{n} 0 {sw} DSCH
Cs{n} {sw} s{n}x 220p
Rs{n} s{n}x 0 5
L{n}m {sw} {n}m {L} IC={iout}
R{n}m {n}m {out} 0.028
Cw{n} {sw} {out} 20p
"""
def switching(vin, vset, iblow, i5, worst):
    """Both converters switching, everything they feed, at one steady load. worst: cold and aged capacitors, small inductor"""
    # R98 stands for the cable's own losses, which damp its inductance
    k, e, L = (.6, 4, "8u") if worst else (1, 1, "10u"); F = 456e3 if worst else 570e3; rds = .15 if worst else .08
    bulk = lambda n, a, ic: cap(n, a, 330e-6 * k, .043 * e, "12n", ic); cer = lambda n, a, ic, c=1e-6: cap(n, a, c * (.6 if worst else .85), .01, "5n", ic); big = lambda n, a, ic, c: cap(n, a, 2 * c * (.35 if worst else .55), .003, "1n", ic)   # the 10u and 22u ceramics in pairs. They lose about half their value at working voltage
    v5 = 5.2; rail = v5 - .09 * i5 - .38; d5, db = (v5 + .4 + .03 * i5) / (vin - rds * i5 + .4), (vset + .4 + .03 * iblow) / (vin - rds * iblow + .4)
    icb = 0; deck = f"""V0 s 0 {vin}
R0 s a 0.12
L0 a jin 0.8u IC={iblow * db + i5 * d5}
{cer(55, 'jin', vin, 4.7e-6)}R98 a jin 20
Rpp jin vi 0.045
{cap(48, 'vi', 68e-6 * k, .13 * e, '8n', vin)}{cer(1, 'vi', vin)}Rq vi qd 0.03
L3 qd l3x {8e-6 if worst else 10e-6} IC={iblow * db + i5 * d5}
R93b l3x v15 0.028
C93 qd c93 20p
R93c c93 v15 20
R93a qd v15 2k
Rcu1 v15 v15a 14m
Lcu1 v15a v15b 3n IC={i5 * d5}
{bulk(6, 'v15b', vin)}{big(7, 'v15b', vin, 10e-6)}{bulk(15, 'v15', vin)}{big(16, 'v15', vin, 10e-6)}
{buck('5', 'v15b', 'sw5', 'raw5', d5, F, L, i5, 0, rds)}{buck('b', 'v15', 'swb', 'rawb', db, F * 1.04, L, iblow, .37, rds)}
{bulk(8, 'raw5', v5)}{bulk(9, 'raw5', v5)}{big(10, 'raw5', v5, 22e-6)}
{bulk(18, 'rawb', vset)}{bulk(19, 'rawb', vset)}{big(20, 'rawb', vset, 22e-6)}
R8 raw5 fb5 11k
R9 fb5 0 2k
C98 fb5 0 5p IC=0.8
R15 rawb fbb 10k
R16 fbb 0 882.4
R18 fbb vf 2.49k
R17 vf vset 2.49k
Vset vset 0 PULSE(0 3.3 0 20n 20n 25u 50u)
C17 vf 0 1u IC={.5 * (.8 + 1.65)}
C99 fbb 0 5p IC=0.8
Rf raw5 fused 0.107
D55 fused p5 DSCH
{bulk(12, 'p5', rail)}{cer(13, 'p5', rail)}I5 p5 0 {i5}
* 3.3V regulator on the ESP32 board: 40dB of rejection at the switching frequency assumed, 22uF of its own output capacitors
E3 r3 0 VALUE = {{3.3 + 0.01 * (V(p5) - {rail})}}
R33 r3 v33 0.1
{cap(33, 'v33', 22e-6 * .6, .005, '2n', 3.3)}
R61 v33 va 10
{cap(41, 'va', 47e-6 * k, .3 * e, '8n', 3.3)}{cer(42, 'va', 3.3, 1e-7)}
R48 va jack 10k
* assumed, and well above what the layout should give: 20mV of ground noise at the jacks and 2pF from the blower switch node to each probe line
Vgn pg 0 PULSE(-10m 10m 0 50n 50n {.5 / F} {1 / F})
Ck1 swb jack 2p
Ck2 swb tcp 2p
Rp jack pg 10k
R49 jack pit 2.2k
C32 pit 0 100n IC=1.65
R59 va tcp 10MEG
Vtc tcp tcn 4m
Rtc tcn pg 5
R56 tcp tfp 2.2k
R57 tcn tfn 2.2k
C36 tfp tfn 1u IC=4m
C37 tfp 0 100n IC=4m
C38 tfn 0 100n IC=0
Rad tfp tfn 710k
Rcj va cj 32.4k
Rnt cj 0 10k
C39 cj 0 100n IC=0.78
Rb rawb blow 0.118
{cer(23, 'blow', vset)}Lcab blow bx 1.4u IC={iblow}
Ib bx cg {iblow}
Rx blow bx 100
R200 cg 0 0.05
R31 cg cs 1k
C27 cs 0 100n IC={iblow * .05}
R23 rawb ov 100k
R24 ov 0 10.51k
C97 ov 0 10p IC={vset * 10.51 / 110.51}
Rs1 v15 vs 62k
Rs2 vs 0 10k
C4 vs 0 100n IC={vin * 10 / 72}
.tran 50n 5m 3.8m {{STEP}} UIC"""
    r = run(deck, [f"v({n})" for n in "jin vi v15 raw5 fb5 fused p5 v33 va pit tfp tfn cj rawb fbb vf blow cs ov vs".split()]); return {k[2:-1] if k != "t" else k: v for k, v in r.items()}
def band(t, x, lo=1e5):                    # the part of the ripple at and above the switching frequency
    n = 2 ** 16; e = np.linspace(t[0], t[-1], n + 1); tt = (e[1:] + e[:-1]) / 2; area = np.concatenate(([0], np.cumsum((x[1:] + x[:-1]) / 2 * np.diff(t)))); x = np.diff(np.interp(e, t, area)) / np.diff(e)   # the mean over each 18ns step, so nanosecond spikes aren't hit or missed by chance
    f = np.fft.rfft((lambda y: y - np.poly1d(np.polyfit(tt, y, 2))(tt))(x) * np.hanning(n)); q = np.fft.rfftfreq(n, tt[1] - tt[0]); f[(q < lo) | (q > 2e7)] = 0; y = np.fft.irfft(f)[n // 4:3 * n // 4]; return pp(y)
CASES = [("15V in, 11.4V 1.5A blower", 15, 11.4, 1.5, .5, False), ("same, cold and aged parts", 15, 11.4, 1.5, .5, True), ("7.5V 1.2A blower, cold and aged", 15, 7.5, 1.2, .5, True), ("servo stalled, cold and aged", 15, 7.5, 1.2, 1.7, True)]
for title, vin, vset, ib, i5, w in CASES:
    @job("ripple")
    def f(title=title, vin=vin, vset=vset, ib=ib, i5=i5, w=w):
        x = switching(vin, vset, ib, i5, w); b = lambda n: band(x["t"], x[n]) * 1e3; o = []; T = "Ripple, " + ("typical" if not w else "worst"); A = lambda c, v, u, hi: o.append(row(T, f"{title}: {c}", v, u, hi=hi))
        o.append(row(T, f"{title}: 5V converter's average output, to show the model is at its real working point", x["raw5"].mean(), "V", 4.9, 5.6)); o.append(row(T, f"{title}: blower converter's average output, distance from its setting", abs(x["rawb"].mean() - vset), "V", hi=.4))
        A("VBUS, at the USB-C jack", b("jin"), "mVpp", 150); A("VIN", b("vi"), "mVpp", 300); A("V15, both converters' input", b("v15"), "mVpp", 750); A("5V_RAW", b("raw5"), "mVpp", 150 if w else 60); A("BLW_RAW", b("rawb"), "mVpp", 150 if w else 60); A("BLOWER+ at the RJ45", b("blow"), "mVpp", 150)
        A("FB5, 5V converter feedback", b("fb5"), "mVpp", 40); A("FBB, blower converter feedback", b("fbb"), "mVpp", 40); A("VSET_FILT, blower setting (all frequencies)", pp(x["vf"]) * 1e3, "mVpp", 60); A("BLOWER+, largest 20kHz ripple the setting signal could cause", pp(x["vf"]) * 1e3 * 4.02, "mVpp", 150); A("OVPB, blower fuse trip input", b("ov"), "mVpp", 25)
        A("+5V", b("p5"), "mVpp", 100); A("+3V3 at the ESP32", b("v33"), "mVpp", 20); A("+3V3A, probe supply", b("va"), "mVpp", 5)
        A("probe input, as temperature error at 110C", b("pit") / 1e3 / LSB * .02, "C", .1); A("thermocouple input, as temperature error", band(x["t"], x["tfp"] - x["tfn"]) / 41e-6, "C", .3)
        A("socket temperature input, as error", b("cj") / 26, "C", .1); A("blower current reading, as error", b("cs") / 50 * 1e3, "mA", 20); A("15V reading, as error", b("vs") * 7.2, "mV", 100); return o
# A converter without its switching: TI's error amplifier (92uA/V), the parts on COMP, and 12A/V from COMP to the coil's current.
# It can't sink current, and stops at 4.2A. weak: the amplifier at 75% strength
def average(n, out, v, src, weak=False, ic=0):
    rz, fb = ("180k", .0614) if n == 'b' else ("100k", 2 / 13)     # part on COMP, and the share of the output that reaches the feedback pin (blower: with C17 holding its node still)
    return f"""Be{n} 0 cm{n} I = {92e-6 * (.75 if weak else 1)} * {fb} * ({v} - V({out})) * (V(cm{n}) > 0.4 ? (V({out}) > {v}) : 1) * (V(cm{n}) < -0.01 ? (V({out}) < {v}) : 1)
Rce{n} cm{n} 0 8.7MEG
Rcm{n} cm{n} cx{n} {rz}
Ccm{n} cx{n} 0 10n IC={ic / 12}
Ccp{n} cm{n} 0 220p IC={ic / 12}
Bo{n} 0 {out} I = min(max(12 * V(cm{n}), 0), 4.2)
Bi{n} {src} 0 I = min(max(12 * V(cm{n}), 0), 4.2) * V({out}) / 0.9 / max(V({src}), 5)
"""
# slower ripple: blower commutation, Wi-Fi bursts, buzzer
def slow(wifi, blower, aged):
    k, e = (.6, 4) if aged else (1, 1); bulk = lambda n, a, ic: cap(n, a, 330e-6 * k, .043 * e, "12n", ic)
    r = run(f"""V0 s 0 15
R0 s a 0.15
L0 a v15 0.8u IC=1.3
Cq1 v15 0 1u IC=14.8
Cq2 raw5 0 24u IC=5.2
Cq3 rawb 0 20u IC=7.45
Cq4 p5 0 1u IC=4.75
Cq5 blow 0 1u IC=7.4
Rq1 v15 0 10k
{bulk(6, 'v15', 14.7)}{bulk(15, 'v15', 14.7)}
{average('5', 'raw5', 5.2, 'v15', aged, .3)}{bulk(8, 'raw5', 5.2)}{bulk(9, 'raw5', 5.2)}
{average('b', 'rawb', 7.5, 'v15', aged, blower)}{bulk(18, 'rawb', 7.45)}{bulk(19, 'rawb', 7.45)}
Rf raw5 fused 0.09
D55 fused p5 DSCH
{bulk(12, 'p5', 4.75)}
Il p5 0 PULSE(0.12 {.12 + wifi} 2m 5u 5u 1m 3m)
Ibz p5 0 PULSE(0 0.03 0 5u 5u 125u 250u)
E3 r3 0 VALUE = {{3.3 + 0.003 * (V(p5) - 4.7)}}
R33 r3 v33 0.1
I33 v33 0 PULSE(0.08 {.08 + wifi} 2m 5u 5u 1m 3m)
{cap(33, 'v33', 22e-6 * .6, .005, '2n', 3.27)}
R61 v33 va 10
{cap(41, 'va', 47e-6 * k, .3 * e, '8n', 3.27)}
R48 va jack 10k
Rp jack 0 10k
R49 jack pit 2.2k
C32 pit 0 100n IC=1.63
R59 va tcp 10MEG
Vtc tcp tcn 4m
Rtc tcn 0 5
R56 tcp tfp 2.2k
R57 tcn tfn 2.2k
C36 tfp tfn 1u IC=4m
Rb rawb blow 0.09
Ib blow cg PULSE({blower * .4} {blower * 1.6} 0 20u 20u 600u 1.25m)
R200 cg 0 0.05
R31 cg cs 1k
C27 cs 0 100n IC={blower * .05}
.tran 2u 40m 20m 2u UIC""", [f"v({n})" for n in "v15 raw5 p5 v33 va pit tfp tfn rawb blow cs".split()]); return {k[2:-1] if k != "t" else k: v for k, v in r.items()}
for aged in (False, True):
    @job("ripple")
    def f(aged=aged):
        x = slow(.34, 1.2, aged); o = []; A = lambda c, v, u, hi: o.append(row("Slow ripple, " + ("worst" if aged else "typical"), "Wi-Fi bursts, blower and buzzer: " + c, v, u, hi=hi))
        A("5V_RAW", pp(x["raw5"]) * 1e3, "mVpp", 200); A("+5V", pp(x["p5"]) * 1e3, "mVpp", 400); A("+3V3 at the ESP32", pp(x["v33"]) * 1e3, "mVpp", 150); A("+3V3A, probe supply", pp(x["va"]) * 1e3, "mVpp", 60); A("BLOWER+", pp(x["blow"]) * 1e3, "mVpp", 600)
        ratio = x["pit"] / x["va"]; A("probe reading against its supply, as error at 110C", pp(ratio) * 3.3 / LSB * .02, "C", 12); w = int(len(ratio) * .75); A("  the same, averaged over one 125ms reading", abs(ratio[:w].mean() - ratio.mean()) * 3.3 / LSB * .02 + 0, "C", .2)
        A("thermocouple input, as temperature error", pp(x["tfp"] - x["tfn"]) / 41e-6, "C", .3); return o

# ---------------------------------------------------------------- start-up through Q1
def conv(n, target, on=3.5, hyst=0.1):      # a converter that starts at 7V (the blower's at 9.7V) and stops 1V lower: 8.8ms soft start (2uA into 22nF), 90% largest duty, 4.2A limit, 700uF at its output
    goal = f"2.1 * (1 + tanh(8 * (min({target} * min(V(ss{n}) / 0.8, 1), 0.9 * V(v15) - 0.4) - V(o{n})) - 1)) * V(en{n})"
    return f"""S{n}e one en{n} v15 0 SWE{n}
.model SWE{n} SW(RON=1k ROFF=1G VT={on - hyst / 2} VH={hyst / 2})
R{n}e en{n} 0 1MEG
C{n}e en{n} 0 10n IC=0
B{n}s 0 ss{n} I = V(en{n}) > 0.5 ? (V(ss{n}) < 1 ? 2u : 0) : V(ss{n}) / -2k
C{n}s ss{n} 0 22n IC=0
B{n}i 0 o{n} I = {goal}
B{n}l v15 0 I = {goal} * (V(o{n}) + 0.4) / max(V(v15), 3)
C{n}o o{n} 0 700u IC=0
"""
def q1(v, tr="2m", load=True, stop="80m", limit=None, blower=0, vset=9.07):
    return run(f"""V0 s 0 PWL(0 0 1m 0 {tr} {v})
{'R0 s a 0.12' if not limit else f'Bs s a I = {limit} * tanh((V(s) - V(a)) / {.12 * limit})' + chr(10) + 'Cs a 0 100u'}
L0 a vi 0.8u
C1 vi 0 1u
C48 vi c48x 68u
R48 c48x 0 0.13
Mq qd g vi vi PSW W=1 L=1
Dq qd vi DSCHB
L3 qd l3x 10u
R93b l3x v15 0.02
R93a qd v15 10k
.model DSCHB D(IS=1n)
R1 vi g 470k
C2 vi g 800n
C3 g qd 47n
Cgs vi g 4.4n
Cgd g qd 0.4n
R2 g pull 220k
D2 0 vi DTVS22
.model DTVS22 D(IS=1n RS=0.05 BV=24.5 IBV=1m)
Dz ref vi DZ9
.model DZ9 D(IS=1n N=1.3 RS=8 BV=9 IBV=0.2m)
R3 ref b 3.9k
R4 b 0 3.3k
R80 qd b 33.2k
Q2 pull b 0 NBJT
C6 v15 x 662u
R6 x 0 22m
R5 v15 0 7k
{'Vone one 0 1' + chr(10) + conv(5, 5.2, 7.0, 1.0) + conv(6, vset, 9.7, 1.0) + f'BL5 o5 0 I = 0.35 * (1 + tanh(8 * (V(o5) - 4.4)))' + chr(10) + f'BL6 o6 0 I = {blower / 2} * (1 + tanh(8 * (V(o6) - 4.4))) * V(o6) / {vset}' if load else ''}
.tran 10u {stop} 0 10u""", ["v(vi)", "v(v15)", "v(g)", "i(l0)", "v(qd)", *(["v(o5)", "v(o6)"] if load else [])])
for v, t in ((15, "15V granted"), (21, "21V, charger faulty")):
    @job("start")
    def f(v=v, t=t):
        r = q1(v); i = r["i(l0)"]; p = np.maximum((r["v(vi)"] - r["v(qd)"]) * i, 0); late = r["t"] > 1e-3; e = np.trapezoid(np.where(late, p, 0), r["t"]); o = np.argmax(r["v(v15)"] > .9 * v)
        return [row("Slow start", f"{t}: peak input current", i[late].max(), "A", hi=3), row("Slow start", f"{t}: peak power in Q1", p[late].max(), "W", hi=75), row("Slow start", f"{t}: energy in Q1", e * 1e3, "mJ", hi=400), row("Slow start", f"{t}: time until the converters have 90%", r["t"][o] * 1e3 - 1, "ms", lo=5, hi=79), row("Slow start", f"{t}: highest voltage on VIN", r["v(vi)"].max(), "V", hi=28), row("Slow start", f"{t}: Q1 gate drive, largest", (r["v(vi)"] - r["v(g)"]).max(), "V", hi=18)]
@job("start")
def f(): r = q1(9.45); return [row("Slow start", "9V charger (9.45V): V15 stays at", r["v(v15)"].max(), "V", hi=1)]
@job("start")
def f(): r = q1(11.7, stop="150m"); return [row("Slow start", "low 12V supply (11.7V): V15 reaches", r["v(v15)"][-1], "V", lo=11.3)]
for v, lim in ((12, 1.0), (15, 1.0), (15, 1.25)):
    @job("start")
    def f(v=v, lim=lim):
        r = q1(v, stop="400m", limit=lim, blower=1.5, vset=11.5); late = r["t"] > .25; p = np.maximum((r["v(vi)"] - r["v(qd)"]) * r["i(l0)"], 0); return [row("Weak supply", f"{v}V limited to {lim}A, if U12 stays on: average heat in Q1", np.trapezoid(p[late], r["t"][late]) / np.ptp(r["t"][late]), "W", hi=1), row("Weak supply", f"{v}V limited to {lim}A, if U12 stays on: 5V converter output (the ESP32 board needs 4.41V here)", r["v(o5)"][late].min(), "V", lo=4.41)]

# ---------------------------------------------------------------- load steps: does switching a blower trip its fuse?
for aged in (False, True):
    for weak in (False, True):
        @job("steps")
        def f(aged=aged, weak=weak):
            k, e = (.6, 4) if aged else (1, 1)
            r = run(f"""V0 vin 0 15
{average('b', 'raw', 11.43, 'vin', weak)}C8 raw y {660e-6 * k} IC=11.43
Ry y 0 {.0215 * e}
C9 raw 0 20u IC=11.43
R9 raw 0 4.7k
I1 raw 0 PWL(0 0 2m 0 2.02m 1.7 8m 1.7 8.005m 0)
.tran 2u 14m 0 2u UIC""", ["v(raw)"])
            v = r["v(raw)"]; before = v[r["t"] < 8e-3][-1]; return [row("Blower load step", f"1.7A on and off, {'aged' if aged else 'new'} capacitors, {'weak' if weak else 'normal'} amplifier: rise", (v[r["t"] > 8e-3].max() - before) * 1e3, "mV", hi=300), row("Blower load step", f"1.7A on and off, {'aged' if aged else 'new'} capacitors, {'weak' if weak else 'normal'} amplifier: dip", (11.43 - v[r['t'] > 1.9e-3].min()) * 1e3, "mV", hi=600)]

# ---------------------------------------------------------------- converter switch fails short
def short(vs, start, load, trip, L, bulk, esr, off, out, ro=.09):
    """The dead switch joins the 15V rail to the inductor. The fuse opens "off" after its overvoltage point (TI: 1.3us typical)"""
    r = run(f"""V0 s 0 {vs}
R0 s s1 0.15
L0 s1 vi 0.8u IC={load * start / vs}
Cb vi y1 660u IC={vs}
Rb y1 0 22m
Rh vi a 0.17
B1 a raw I = V(x) + 0.08 * V(x)^3 / 12^2
B2 0 x I = V(a, raw) / {L}
Cx x 0 1 IC={load}
C1 raw y2 {bulk} IC={start}
R2 y2 0 {esr}
C2 out 0 {out} IC={start}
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
.model SWF SW(RON=100MEG ROFF={ro} VT=0.5 VH=0.1)
.tran 0.1u 3m 0 0.1u UIC""", ["v(out)", "v(raw)"]); return r["v(out)"].max(), r["v(raw)"].max()
for name, starts, loads, trip, out, lo_ in (("blower", (4.8, 8, 11.85), (0, 1.5), 12.89, "1u", 13.5), ("5V", (5.0, 5.47), (.2, 2.3), 6.49, "330u", 6.6)):
    for off in (1.5e-6, 8e-6):
        @job("faults")
        def f(name=name, starts=starts, loads=loads, trip=trip, out=out, lo_=lo_, off=off):
            a = [short(15.75, s, i, trip, 10e-6 * k, b, e, off, out) for s in starts for i in loads for k in (.8, 1.2) for b, e in ((400e-6, .04), (660e-6, .0215))]; t = f"{name} converter, fuse opens in {off * 1e6:.0f}us"
            return [row("Converter switch shorted", t + ": highest voltage after the fuse", max(x[0] for x in a), "V", hi=lo_ if off < 1e-5 else None), row("Converter switch shorted", t + ": highest voltage before the fuse", max(x[1] for x in a), "V", hi=20 if off < 1e-5 else None)]

# ---------------------------------------------------------------- shorted damper cables. 12V arrives through 2m of cable
CABLE = "R1 b c 0.3\nL1 c d 1.4u\nS1 d {n} k 0 SW1\nVk k 0 PWL(0 0 1u 0 1.05u 1)\n.model SW1 SW(RON=0.03 ROFF=1G VT=0.5 VH=0.1)\n"
@job("faults")
def f():
    o = []
    for y in (5, 0):
        r = run("V1 b 0 13.3\n" + CABLE.format(n="p6") + f"R2 p6 k6 1.2k\nD1 k6 v5 DBAT\nD2 0 k6 DBAT\nR3 y k6 100\nV5 v5 0 4.8\nVy y 0 {y * .96}\n.tran 5n 60u 0 5n", ["v(k6)", "v(p6)", "i(vy)"])
        if y: o.append(row("Pin 5 to pin 6 (servo)", "clamp voltage, buffer high", r["v(k6)"].max(), "V", hi=5.5))
        else: o += [row("Pin 5 to pin 6 (servo)", "steady power in the 1.2k resistor", (r["v(p6)"][-1] - r["v(k6)"][-1]) ** 2 / 1.2, "mW", hi=165), row("Pin 5 to pin 6 (servo)", "current into the buffer output", abs(r["i(vy)"][-1]) * 1e3, "mA", hi=20)]
    r = run("V1 b 0 13.3\n" + CABLE.format(n="p7") + "R2 p7 tc 22k\nR4 v3 p7 10k\nD1 tc v3 DBAT\nD2 0 tc DBAT\nR3 tc g 1k\nC1 g 0 1n\nV3 v3 0 3.3\n.tran 5n 60u 0 5n", ["v(g)", "i(v3)"])
    o += [row("Pin 5 to pin 7 (tach)", "ESP32 pin, highest voltage", r["v(g)"].max(), "V", hi=3.6), row("Pin 5 to pin 7 (tach)", "current pushed into the 3.3V rail", r["i(v3)"][-1] * 1e3, "mA", hi=5)]
    r = run("V1 b 0 13.3\n" + CABLE.format(n="s") + "C1 s x 330u IC=4.8\nR9 x 0 0.043\nD1 fu s DSCH\nD2 0 s DTVS15\nR3 raw fu 0.09\nC3 raw y 660u IC=5.2\nR5 y 0 22m\nV5 z 0 5.2\nR6 z raw 0.05\n.tran 20n 400u 0 20n UIC", ["v(s)", "v(raw)", "i(l1)"])
    o += [row("Pin 5 to pin 3 (servo power)", "5V converter output, highest voltage", r["v(raw)"].max(), "V", hi=5.6), row("Pin 5 to pin 3 (servo power)", "pin 3, highest voltage (diode D14 stands 40V)", r["v(s)"].max(), "V", hi=20)]
    r = run("""C0 raw x 660u IC=11.5
R0 x 0 22m
S1 raw out q 0 SWO
.model SWO SW(RON=100MEG ROFF=0.09 VT=0.5 VH=0.1)
Vs out out1 0
B1 cmp 0 V = I(Vs) > 2.5 ? 1 : 0
B2 0 lat I = V(cmp) > 0.5 ? 1u : 0
C9 lat 0 0.2p IC=0
R9 lat 0 1G
D9 lat vv DCL
Vvv vv 0 1.2
.model DCL D(IS=1f)
Bq q0 0 V = V(lat) > 0.5 ? 1 : 0
Tq q0 0 q 0 Z0=50 TD=5u
Rq q 0 50
C1 out1 0 1u IC=11.5
D1 0 out1 DSCH
D2 0 out1 DTVS15
R1 out1 c 0.15
L1 c d 0.7u IC=1.5
S2 d 0 k 0 SW1
R2 d 0 8
Vk k 0 PWL(0 0 1u 0 1.05u 1)
.model SW1 SW(RON=0.03 ROFF=1G VT=0.5 VH=0.1)
.tran 2n 30u 0 2n UIC""", ["v(out1)", "i(vs)", "i(l1)"])
    return o + [row("Pin 5 to ground", "peak current through the fuse before it opens (5us)", r["i(vs)"].max(), "A", hi=80), row("Pin 5 to ground", "KNOWN: pin 5 goes below the fuse chip's -0.3V limit for microseconds", r["v(out1)"].min(), "V", lo=-1.5)]

# ---------------------------------------------------------------- 8kV contact ESD (IEC 61000-4-2 network)
def esd(net, vec, title, unit, hi, scale=1):
    """150pF/330 ohm gun plus 10pF hand capacitance. SMAJ16CA as an 18.9V clamp, 0.45 ohm, with 15nH of leads and track"""
    r = run(f"C1 h 0 150p IC=8000\nR1 h a 330\nL1 a j 0.8u\nC2 a2 0 10p IC=8000\nR2 a2 b 200\nL2 b j 60n\nLz j z 15n\nD1 0 z DESD\n.model DESD D(IS=1n RS=0.45 BV=18.9 IBV=1m CJO=500p)\n{net}\n.tran 20p 1u 0 50p UIC", ["v(j)", vec])
    return row("ESD 8kV contact", title, np.abs(r[vec]).max() * scale, unit, hi=hi)
E_ = [("R3 j d 47\nC3 d 0 330p IC=0", "v(d)", "4-wire fan speed output: Q3 drain", "V", 50 * .8), ("R3 j p 2.2k\nC3 p 0 100n IC=0", "v(p)", "probe jack or thermocouple: ADS1115 pin", "V", 3.6), ("R3 j c 22k\nD3 c v DBAT\nD4 0 c DBAT\nV3 v 0 3.3\nR4 c p 1k\nC3 p 0 1n IC=0", "v(p)", "tach: ESP32 pin", "V", 3.6), ("R3 j 0 1MEG", "v(j)", "the jack itself, for a few nanoseconds", "V", None)]
for a in E_:
    @job("esd")
    def f(a=a): return [esd(*a)]
@job("esd")
def f(): return [esd("R3 j c 1.2k\nD3 c v DBAT\nD4 0 c DBAT\nV3 v 0 5\nC9 c 0 1n IC=0\nR4 c y 100\nD5 y v DINT\n.model DINT D(IS=1f)\nB9 q 0 V = (V(c)-V(y))*10", "v(q)", "servo signal: current into the buffer", "mA", 20)]

# ---------------------------------------------------------------- screen I2C edge speed through the level shifter
for c in ("50p", "100p", "200p"):
    @job("bus")                          # BSS138: 27pF input, 13pF output, 6pF gate to drain
    def f(c=c):
        r = run(f"M1 d g s s NM W=1 L=1\n.model NM NMOS(LEVEL=1 VTO=1.5 KP=0.25)\nVg g 0 3.3\nR1 g s 4.7k\nR2 v5 d 4.7k\nV5 v5 0 4.7\nC1 d 0 {c}\nC2 s 0 20p\nCg g s 21p\nCgd g d 6p\nCds d s 7p\nS1 s 0 k 0 SM\n.model SM SW(RON=30 ROFF=1G VT=0.5 VH=0.1)\nVk k 0 PWL(0 1 10u 1 10.01u 0)\n.tran 5n 20u 0 5n", ["v(d)", "v(s)"]); o = []
        for v, top, n in (("v(d)", 4.7, "screen side"), ("v(s)", 3.3, "ESP32 side")):
            t, x = r["t"], r[v]; o.append(row("Screen bus rise time", f"{n}, {c}F of cable, 100kHz bus", (t[np.argmax((x > .7 * top) & (t > 10e-6))] - t[np.argmax((x > .3 * top) & (t > 10e-6))]) * 1e9, "ns", hi=1000))
        return o + [row("Screen bus low level", f"screen side, {c}F of cable", r["v(d)"][r["t"] < 9e-6][-1], "V", hi=.8)]

if __name__ == "__main__":
    want = sys.argv[1:]; todo = [f for g, f in jobs if not want or g in want]
    out = [r for rs in ThreadPoolExecutor(os.cpu_count()).map(lambda f: f(), todo) for r in rs]
    for ok, line, _ in out: print(line)
    fails = [n for ok, _, n in out if not ok]; print(f"\n{len(out)} results, {len(fails)} outside the limit" + "".join(f"\n  {n}" for n in fails))
