#!/usr/bin/env python3
"""Writes the daughter board schematic into the folder above. Run: python3 make_schematic.py"""
import csv, json, os, re, sys
from schlib import *
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.dirname(HERE)

# ---------------------------------------------------------------- symbols
L = Lib()
I, O, B, PI, PO, PA, OC, NCP = "input", "output", "bidirectional", "power_in", "power_out", "passive", "open_collector", "no_connect"
C2 = '(polyline (pts (xy -1.6 0.5) (xy 1.6 0.5)) (stroke (width 0.35) (type default)) (fill (type none)))(polyline (pts (xy -1.6 -0.5) (xy 1.6 -0.5)) (stroke (width 0.35) (type default)) (fill (type none)))'
L.two("R", "R", '(rectangle (start -0.9 2.54) (end 0.9 -2.54) (stroke (width 0.2) (type default)) (fill (type none)))')
L.two("C", "C", line((0, 2.54), (0, 0.5)) + line((0, -2.54), (0, -0.5)) + C2)
L.two("CP", "C", line((0, 2.54), (0, 0.5)) + line((0, -2.54), (0, -0.5)) + C2 + line((-1.7, 1.5), (-0.9, 1.5)) + line((-1.3, 1.9), (-1.3, 1.1)))
L.two("L", "L", "".join(f"(arc (start 0 {y}) (mid 0.635 {y - 0.635}) (end 0 {round(y - 1.27, 2)}) {ST})" for y in (2.54, 1.27, 0, -1.27)))
L.two("FB", "FB", LEAD + '(rectangle (start -0.7 1.27) (end 0.7 -1.27) (stroke (width 0.2) (type default)) (fill (type outline)))')
L.two("F", "F", '(rectangle (start -0.7 2.54) (end 0.7 -2.54) (stroke (width 0.2) (type default)) (fill (type none)))' + line((0, 2.54), (0, -2.54)))
L.two("NTC", "RT", '(rectangle (start -0.9 2.54) (end 0.9 -2.54) (stroke (width 0.2) (type default)) (fill (type none)))' + line((-1.6, -2.2), (-1.6, -1.4), (1.6, 1.8)))
L.two("PTC", "F", '(rectangle (start -0.7 2.54) (end 0.7 -2.54) (stroke (width 0.2) (type default)) (fill (type none)))' + line((-1.4, -1.9), (-1.4, -1.2), (1.4, 1.6)))
L.two("DS", "D", LEAD + line((-1.1, -1.1), (1.1, -1.1), (0, 0.9), (-1.1, -1.1)) + line((-1.5, 0.5), (-1.1, 0.9), (1.1, 0.9), (1.5, 1.3)))  # pin 1 = cathode, on top
L.two("TVS", "D", LEAD + line((-1.1, -1.1), (1.1, -1.1), (0, 0.9), (-1.1, -1.1)) + line((-1.5, 0.5), (-1.1, 0.9), (1.1, 0.9), (1.5, 1.3)))
for n, up in (("GND", False), ("+5V", True), ("+3V3", True), ("+3V3A", True), ("V15", True), ("CABLE_GND", False), ("PWR_FLAG", True)): L.power(n, up)
L.syms["PWR_FLAG"] = L.syms["PWR_FLAG"].replace("pin power_in", "pin power_out").replace('"#PWR"', '"#FLG"')

L.two("LED", "D", LEAD + line((-1.1, 1.1), (1.1, 1.1), (0, -0.9), (-1.1, 1.1)) + line((-1.1, -0.9), (1.1, -0.9)) + line((1.5, 0.3), (2.3, -0.5)) + line((1.5, -0.4), (2.3, -1.2)), top="2")  # pin 2 = anode, on top: pad 1 of KiCad's LED footprint is the cathode
L.two("ZENER", "D", LEAD + line((-1.1, -1.1), (1.1, -1.1), (0, 0.9), (-1.1, -1.1)) + line((-1.5, 0.5), (-1.1, 0.9), (1.1, 0.9), (1.5, 1.3)))
L.two("TVS2", "D", LEAD + line((-1, -1.2), (1, -1.2), (0, 0), (-1, -1.2)) + line((-1, 1.2), (1, 1.2), (0, 0), (-1, 1.2)) + line((-1.4, -0.4), (-1, 0), (1, 0), (1.4, 0.4)))
L.chip("USB_C_16P", [], [("A4,A9,B4,B9", "VBUS", PA), ("A5", "CC1", B), ("B5", "CC2", B), ("A6,B6", "D+", B), ("A7,B7", "D-", B), ("A8", "SBU1", B), ("B8", "SBU2", B), ("A1,A12,B1,B12", "GND", PA), ("S1", "SHIELD", PA)], 8)
# As in KiCad's footprint, pads 20, 23, 32 and 34 also cover pins 21-22, 24-25, 33 and 35.
L.chip("TPS25730D", [("23", "VBUS_IN", PI), ("32", "VBUS", PI), ("28", "CC1", B), ("29", "CC2", B), ("38", "VIN_3V3", PA), ("8", "I2Ct_SDA", I), ("9", "I2Ct_SCL", I), ("27", "RESERVED", I), ("26,36", "RESERVED", I), ("11,12,14,16,17,31,34,39", "GND", PI), ("15,30,40", "DRAIN", PA)],
       [("20", "PPHV", PO), ("1", "LDO_3V3", PO), ("4", "LDO_1V5", PO), ("2", "ADCIN1", I), ("3", "ADCIN2", I), ("5", "ADCIN3", I), ("7", "ADCIN4", I), ("18", "~{FAULT_IN}", I), ("19", "~{SINK_EN}", OC), ("6", "CAP_MIS", OC), ("37", "PLUG_EVENT", OC), ("10", "DBG_ACC", OC), ("13", "PLUG_FLIP", OC)], 14)
L.chip("TVS2200", [("4,5,6", "IN", PA)], [("1,2,3,7", "GND", PI)], 8)
L.chip("NUP2105L", [("1", "IO1", PA), ("2", "IO2", PA)], [("3", "GND", PA)], 7)
L.chip("ADS1115", [("4", "AIN0", I), ("5", "AIN1", I), ("6", "AIN2", I), ("7", "AIN3", I)], [("8", "VDD", PI), ("10", "SCL", I), ("9", "SDA", B), ("1", "ADDR", I), ("2", "ALERT", OC), ("3", "GND", PI)], 9)
L.chip("TERMINAL_2", [("1", "+", PA), ("2", "-", PA)], [], 7)
L.chip("TPS54331", [("2", "VIN", PI), ("3", "EN", I), ("4", "SS", PA), ("7", "GND", PI), ("9", "GND/pad", PI)], [("1", "BOOT", PA), ("8", "PH", PO), ("5", "VSENSE", I), ("6", "COMP", PA)], 10)
L.chip("TPS259631", [("4", "IN", PI), ("3", "ENUV", I), ("8", "OVLO", I), ("1", "GND", PI), ("9", "PAD", PI)], [("5", "OUT", PO), ("6", "~{FLT}", OC), ("7", "ILM", PA), ("2", "DVDT", PA)], 10)
L.chip("74HC123", [("1", "1~{A}", I), ("2", "1B", I), ("3", "1~{R}", I), ("9", "2~{A}", I), ("10", "2B", I), ("11", "2~{R}", I), ("8", "GND", PI)], [("16", "VCC", PI), ("15", "1RxCx", PA), ("14", "1Cx", PA), ("13", "1Q", O), ("4", "1~{Q}", O), ("7", "2RxCx", PA), ("6", "2Cx", PA), ("5", "2Q", O), ("12", "2~{Q}", O)], 12)
L.chip("74HC08", [("1", "1A", I), ("2", "1B", I), ("4", "2A", I), ("5", "2B", I), ("9", "3A", I), ("10", "3B", I), ("12", "4A", I), ("13", "4B", I), ("7", "GND", PI)], [("14", "VCC", PI), ("3", "1Y", O), ("6", "2Y", O), ("8", "3Y", O), ("11", "4Y", O)], 10)
L.chip("74AHCT125", [("2", "1A", I), ("1", "1~{OE}", I), ("5", "2A", I), ("4", "2~{OE}", I), ("9", "3A", I), ("10", "3~{OE}", I), ("12", "4A", I), ("13", "4~{OE}", I), ("7", "GND", PI)], [("14", "VCC", PI), ("3", "1Y", O), ("6", "2Y", O), ("8", "3Y", O), ("11", "4Y", O)], 10)
L.chip("RJ45_8P8C", [("1", "1/Fan-PWM", PA), ("2", "2/Unused", PA), ("3", "3/Servo-5V", PA), ("4", "4/Ground", PA), ("5", "5/Blower+", PA), ("6", "6/Servo-signal", PA), ("7", "7/Tach", PA), ("8", "8/Servo-ground", PA), ("SH", "Shield", PA)], [], 12)
L.chip("NMOS_SOT23", [("1", "G", I)], [("3", "D", PA), ("2", "S", PA)], 6)
L.chip("PMOS_DPAK", [("3", "S", PA), ("1", "G", I)], [("2", "D/tab", PA)], 7)
L.chip("NPN_SOT23", [("1", "B", I)], [("3", "C", PA), ("2", "E", PA)], 6)
L.chip("JACK_2.5MM", [("2", "Tip", PA), ("1", "Sleeve", PA), ("3", "Switch", PA)], [], 7)
L.chip("TC_JACK_K", [("1", "+yellow", PA), ("2", "-red", PA)], [], 8)
j1 = "3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V G".split(); j3 = "G TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 G G".split()
nm = lambda s: {"3V3": "3V3", "5V": "5V", "G": "GND", "RST": "RST", "TX": "TX/43", "RX": "RX/44", "19": "19/USB_D-", "20": "20/USB_D+"}.get(s, "GPIO" + s)
L.chip("ESP32-S3-DevKitC-1", [(str(i + 1), nm(s), {"3V3": PO if i == 0 else PA, "5V": PI, "G": PI}.get(s, B)) for i, s in enumerate(j1)], [(str(i + 23), nm(s), PA if s == "G" else B) for i, s in enumerate(j3)], 18)
L.chip("PCF8574", [("14", "SCL", I), ("15", "SDA", B), ("1", "A0", I), ("2", "A1", I), ("3", "A2", I), ("13", "~{INT}", OC), ("8", "GND", PI)], [("16", "VDD", PI), ("4", "P0", B), ("5", "P1", B), ("6", "P2", B), ("7", "P3", B), ("9", "P4", B), ("10", "P5", B), ("11", "P6", B), ("12", "P7", B)], 9)
L.chip("LCD_16x2", [("2", "VDD", PA), ("3", "V0 contrast", PA), ("4", "RS", PA), ("5", "R/W", PA), ("6", "E", PA), ("7", "D0", PA), ("8", "D1", PA), ("9", "D2", PA), ("10", "D3", PA)], [("15", "Light+", PA), ("16", "Light-", PA), ("11", "D4", PA), ("12", "D5", PA), ("13", "D6", PA), ("14", "D7", PA), ("1", "GND", PA)], 14)
L.chip("BUTTON", [("1", "1", PA)], [("2", "2", PA)], 6)
L.chip("BUZZER", [("1", "1", PA)], [("2", "2", PA)], 6)
L.chip("TRIMMER", [("1", "1", PA), ("3", "3", PA)], [("2", "wiper", PA)], 8)
L.chip("TESTPOINT", [("1", "TP", PA)], [], 4)

D = Design("heatermeter-daughter", "HeaterMeter ESP32", L, {"GND": 0, "CABLE_GND": 0, "+5V": 1, "+3V3": 1, "+3V3A": 1, "V15": 1})
# Parts with a JLC number are soldered by the board factory. The rest are through-hole, for hand soldering.
def fp(kind, val):
    if kind == "CP": return "Capacitor_THT:CP_Radial_D10.0mm_P5.00mm" if val.startswith("330u") else "Capacitor_THT:CP_Radial_D6.3mm_P2.50mm"
    return {"F": "Fuse:Fuseholder_Clip-5x20mm_Littelfuse_111_Inline_P20.00x5.00mm_D1.05mm_Horizontal", "NTC": "Capacitor_THT:C_Disc_D3.0mm_W2.0mm_P2.50mm", "LED": "LED_THT:LED_D3.0mm"}[kind]
D.fp = fp
n = {}
def r(p): n[p] = n.get(p, 0) + 1; return f"{p}{n[p]}"
R = lambda v: smd("R", r("R"), v)
C = lambda v: smd("C", r("C"), v)
BULK = lambda: ("CP", r("C"), "330u 35V", dict(MPN="EEU-FR1V331U", MFR="Panasonic"))   # low ESR. The large outputs also absorb the surge if a converter switch fails short
SMALL = lambda: ("CP", r("C"), "47u 50V", dict(MPN="EEU-FR1H470", MFR="Panasonic"))
SCHOTTKY = lambda ref=None: ("DS", ref or r("D"), "40V 3A Schottky", dict(MPN="B340B-13-F", MFR="Diodes Inc", fp="Diode_SMD:D_SMB", JLC="C85099"))
SIG = lambda: ("DS", r("D"), "BAT43W", dict(MPN="BAT43W-7-F", MFR="Diodes Inc", fp="Diode_SMD:D_SOD-123", JLC="C134398"))
CATCH = lambda: ("DS", r("D"), "60V 5A Schottky", dict(MPN="PDS560-13", MFR="Diodes Inc", fp="Diode_SMD:D_PowerDI-5", JLC="C96109"))   # in the converters: little leakage when hot, which is what makes a hot Schottky run away
CLAMP = lambda: ("TVS", r("D"), "SMBJ13A", dict(MPN="SMBJ13A-13-F", MFR="Diodes Inc", fp="Diode_SMD:D_SMB", JLC="C135042"))
COIL = lambda ref=None: ("L", ref or r("L"), "10uH 7.5A", dict(MPN="SRP1038A-100M", MFR="Bourns", fp="hm:Bourns_SRP1038A", JLC="C780184"))
ESDS = lambda: ("TVS2", r("D"), "SMF16CA", dict(MPN="SMF16CA", MFR="Littelfuse", fp="Diode_SMD:D_SOD-123F", JLC="C1851354"))   # the same clamp in a smaller case, to fit beside the RJ45
ESD = lambda: ("TVS2", r("D"), "SMAJ16CA", dict(MPN="SMAJ16CA-13-F", MFR="Diodes Inc", fp="Diode_SMD:D_SMA", JLC="C134960"))   # both directions, 16V standoff: survives 12V from a shorted cable
# value: (package, maker's part, maker, JLCPCB part). "any": any maker's part of the same value and rating will do
FACTORY = {"750 1%": ("R_0603_1608Metric", "RC0603FR-07750RL", "Yageo or any", "C114635"), "510 1%": ("R_0603_1608Metric", "0603WAF5100T5E", "Uniroyal or any", "C23193"), "910 1%": ("R_0603_1608Metric", "RMCF0603FT910R", "Stackpole or any", "C2595311"),
           "10k 1%": ("R_0603_1608Metric", "0603WAF1002T5E", "Uniroyal or any", "C25804"), "2.2k 1%": ("R_0603_1608Metric", "0603WAF2201T5E", "Uniroyal or any", "C4190"), "1k 1%": ("R_0603_1608Metric", "0603WAF1001T5E", "Uniroyal or any", "C21190"),
           "470 1%": ("R_0603_1608Metric", "0603WAF4700T5E", "Uniroyal or any", "C23179"), "10n 50V X7R": ("C_0603_1608Metric", "0603B103K500NT", "FH or any", "C57112"), "100n 50V X7R": ("C_0603_1608Metric", "CC0603KRX7R9BB104", "Yageo or any", "C14663"),
           "330p 50V C0G": ("C_0603_1608Metric", "CL10C331JB8NNNC", "Samsung or any", "C1664"), "4.7u 50V X7R": ("C_1206_3216Metric", "1206B475K500NT", "FH or any", "C29823"), "10u 25V X5R": ("C_0805_2012Metric", "CL21A106KAYNNNE", "Samsung or any", "C15850"),
           "10k 0.1%": ("R_0603_1608Metric", "RT0603BRD0710KL", "Yageo", "C95204"), "100k 0.1%": ("R_0603_1608Metric", "RT0603BRD07100KL", "Yageo", "C122538"), "11k 1%": ("R_0603_1608Metric", "0603WAF1102T5E", "Uniroyal or any", "C25950"), "2k 1%": ("R_0603_1608Metric", "0603WAF2001T5E", "Uniroyal or any", "C22975"),
           "100k 1%": ("R_0603_1608Metric", "0603WAF1003T5E", "Uniroyal or any", "C25803"), "330k 1%": ("R_0603_1608Metric", "0603WAF3303T5E", "Uniroyal or any", "C23137"), "47k 1%": ("R_0603_1608Metric", "0603WAF4702T5E", "Uniroyal or any", "C25819"), "68k 1%": ("R_0603_1608Metric", "0603WAF6802T5E", "Uniroyal or any", "C23231"), "180k 1%": ("R_0603_1608Metric", "0603WAF1803T5E", "Uniroyal or any", "C22827"), "220p 50V X7R": ("C_0603_1608Metric", "CL10B221KB8NNNC", "Samsung or any", "C1603"), "22n 50V X7R": ("C_0603_1608Metric", "CL10B223KB8NNNC", "Samsung or any", "C21122"),
           "10u 50V X5R": ("C_1206_3216Metric", "CL31A106KBHNNNE", "Samsung", "C13585"), "22u 25V X5R": ("C_1206_3216Metric", "CL31A226KAHNNNE", "Samsung", "C12891"),
           "470k 1%": ("R_0603_1608Metric", "0603WAF4703T5E", "Uniroyal or any", "C23178"), "220k 1%": ("R_0603_1608Metric", "0603WAF2203T5E", "Uniroyal or any", "C22961"), "3.9k 1%": ("R_0603_1608Metric", "0603WAF3901T5E", "Uniroyal or any", "C23018"), "3.3k 1%": ("R_0603_1608Metric", "0603WAF3301T5E", "Uniroyal or any", "C22978"), "4.7k 1%": ("R_0603_1608Metric", "0603WAF4701T5E", "Uniroyal or any", "C23162"), "62k 1%": ("R_0603_1608Metric", "0603WAF6202T5E", "Uniroyal or any", "C23221"), "27k 1%": ("R_0603_1608Metric", "0603WAF2702T5E", "Uniroyal or any", "C22967"), "39k 1%": ("R_0603_1608Metric", "0603WAF3902T5E", "Uniroyal or any", "C23153"), "150k 1%": ("R_0603_1608Metric", "0603WAF1503T5E", "Uniroyal or any", "C22807"), "22k 1%": ("R_0603_1608Metric", "0603WAF2202T5E", "Uniroyal or any", "C31850"), "100 1%": ("R_0603_1608Metric", "0603WAF1000T5E", "Uniroyal or any", "C22775"), "47 1%": ("R_0603_1608Metric", "0603WAF470JT5E", "Uniroyal or any", "C23182"), "82 1%": ("R_0603_1608Metric", "0603WAF820JT5E", "Uniroyal or any", "C23255"), "1M 1%": ("R_0603_1608Metric", "0603WAF1004T5E", "Uniroyal or any", "C22935"), "10M 1%": ("R_0603_1608Metric", "0603WAF1005T5E", "Uniroyal or any", "C7250"), "10 1%": ("R_0603_1608Metric", "0603WAF100JT5E", "Uniroyal or any", "C22859"), "32.4k 1%": ("R_0603_1608Metric", "0603WAF3242T5E", "Uniroyal or any", "C13187"), "7.5k 1%": ("R_0603_1608Metric", "0603WAF7501T5E", "Uniroyal or any", "C23234"),
           "33.2k 1%": ("R_0603_1608Metric", "RC0603FR-0733K2L", "Yageo or any", "C185338"), "42.2k 1%": ("R_0603_1608Metric", "CRCW060342K2FKEA", "Vishay or any", "C844563"), "2.49k 0.1%": ("R_0603_1608Metric", "TD03G2491BT", "FH or any", "C666964"), "1k 0.1%": ("R_0603_1608Metric", "RT0603BRD071KL", "Yageo", "C110776"),
           "1.2k 1% 1206": ("R_1206_3216Metric", "1206W4F1201T5E", "Uniroyal or any", "C17891"), "4.7k 1% 1206": ("R_1206_3216Metric", "1206W4F4701T5E", "Uniroyal or any", "C17936"), "1n 50V C0G": ("C_0603_1608Metric", "CL10C102JB8NNNC", "Samsung or any", "C163508"), "47n 50V X7R": ("C_0603_1608Metric", "CL10B473KB8NNNC", "Samsung or any", "C1622"),
           "1u 50V X7R": ("C_0805_2012Metric", "CL21B105KBFNNNE", "Samsung or any", "C28323")}
def smd(kind, ref, v):
    f, m, maker, jlc = FACTORY[v]; return (kind, ref, v, dict(MPN=m, MFR=maker, JLC=jlc, fp=("Resistor_SMD:" if kind == "R" else "Capacitor_SMD:") + f))
via = lambda net, part, far: [net, (*part[:3], far, *part[3:])]
def nmos(s, x, y, g, d, src): s.chip("NMOS_SOT23", r("Q"), "BSS138", x, y, {"1": g, "3": d, "2": src}, "Package_TO_SOT_SMD:SOT-23", MPN="BSS138", MFR="onsemi", JLC="C52895")
def npn(s, x, y, b, c, e): s.chip("NPN_SOT23", r("Q"), "MMBT3904", x, y, {"1": b, "3": c, "2": e}, "Package_TO_SOT_SMD:SOT-23", MPN="MMBT3904", MFR="JSCJ or any", JLC="C20526")
def efuse(s, x, y, nets):
    s.chip("TPS259631", r("U"), "TPS259631", x, y, {"1": "GND", "9": "GND", **nets}, "Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias", MPN="TPS259631DDAR", MFR="TI", JLC="C2155778")
def buck(s, x, y, vin, sw, k, caps, rc, rv, en):     # k: 5 or B, the end of every net name
    s.chip("TPS54331", r("U"), "TPS54331", x, y, {"2": vin, "3": en, "4": via("CSS" + k, smd("C", caps[0], "22n 50V X7R"), "GND"), "7": "GND", "9": "GND", "1": via("BOOT" + k, smd("C", r("C"), "100n 50V X7R"), sw), "8": sw, "5": "FB" + k, "6": "COMP" + k}, "Package_SO:Texas_HSOP-8-1EP_3.9x4.9mm_P1.27mm_ThermalVias", MPN="TPS54331DDAR", MFR="TI", JLC="C90761")
    s.column(x + 30, y + 23, ["COMP" + k, smd("R", rc, rv), "COMPX" + k, smd("C", caps[1], "10n 50V X7R"), "GND"]); s.column(x + 52, y + 23, ["COMP" + k, smd("C", caps[2], "220p 50V X7R"), "GND"])
def tp(s, x, y, nets):
    for i, t in enumerate(nets): s.chip("TESTPOINT", r("TP"), t.replace("+", ""), x + i * 30.48, y, {"1": t}, "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm")

# ---------------------------------------------------------------- 1 power input
s = Sheet(D, "1-power-input", "1 Power input", 2)
s.frame(10, 10, 400, 118, "USB-C input, asks the charger for 15V", "The factory solders this block, except F1 and C48. Resistors tell U12 to ask for 15V at 2A, and up to 3A. This port is for power only: firmware loads through the ESP32 board's own port.")
s.chip("USB_C_16P", "J1", "USB-C, power only", 42, 62, {"A4": "VBUS", "A5": "CC1", "B5": "CC2", "A6": "NC", "A7": "NC", "A8": "NC", "B8": "NC", "A1": "GND", "S1": "GND"}, "Connector_USB:USB_C_Receptacle_GCT_USB4085", MPN="USB4085-GF-A", MFR="GCT", JLC="C7095263")
s.chip("TPS25730D", "U12", "TPS25730D", 175, 66, {"23": "VBUS", "32": "VBUS", "28": "CC1", "29": "CC2", "38": "VIN_3V3", "8": "GND", "9": "GND", "27": "GND", "26": "GND", "11": "GND", "15": "PD_DRAIN", "20": "VIN_RAW", "1": "LDO_3V3", "4": "LDO_1V5", "2": "ADCIN1", "3": "ADCIN2", "5": "ADCIN3", "7": "ADCIN4", "18": via("PD_FAULT_IN", smd("R", "R81", "10k 1%"), "LDO_3V3"), "19": "NC", "6": "NC", "37": "NC", "10": "NC", "13": "NC"}, "Package_DFN_QFN:Texas_REF0038A_WQFN-38-2EP_6x4mm_P0.4", MPN="TPS25730DREFR", MFR="TI", JLC="C22438973")
for i, (low, what) in enumerate((("2.2k 1%", "min 15V"), ("10k 1%", "max 15V"), ("1k 1%", "x"), ("470 1%", "3A max"))):
    x = 252 + i * 38; s.column(x, 28, ["LDO_3V3", smd("R", f"R{82 + 2 * i}", "10k 1%"), f"ADCIN{i + 1}", smd("R", f"R{83 + 2 * i}", low), "GND"]); s.column(x + 19, 40, [f"ADCIN{i + 1}", smd("C", f"C{49 + i}", "10n 50V X7R"), "GND"]); s.note(x - 6, 66, ("lowest 15V", "highest 15V", "needs 2A", "up to 3A")[i])
for x, net, part in ((252, "LDO_3V3", smd("C", "C53", "10u 25V X5R")), (130, "VIN_3V3", smd("C", "C73", "10u 25V X5R")), (274, "LDO_1V5", smd("C", "C54", "10u 25V X5R")), (296, "VBUS", smd("C", "C55", "4.7u 50V X7R")), (318, "CC1", smd("C", "C56", "330p 50V C0G")), (340, "CC2", smd("C", "C57", "330p 50V C0G")), (362, "VBUS", ("DS", "D27", "40V 3A Schottky", dict(MPN="B340B-13-F", MFR="Diodes Inc", fp="Diode_SMD:D_SMB", JLC="C85099"))), (384, "VIN_RAW", ("CP", "C48", "68u 35V", dict(MPN="EEU-FR1V680", MFR="Panasonic")))): s.column(x, 82, [net, part, "GND"])
s.column(200, 82, ["VIN", C("1u 50V X7R"), "GND"])
s.chip("TVS2200", r("D"), "TVS2200", 42, 104, {"4": "VBUS", "1": "GND"}, "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm", MPN="TVS2200DRVR", MFR="TI", JLC="C523793")
s.chip("NUP2105L", "D28", "NUP2105L", 100, 104, {"1": "CC1", "2": "CC2", "3": "GND"}, "Package_TO_SOT_SMD:SOT-23", MPN="NUP2105LT1G", MFR="onsemi", JLC="C14486")
s.column(222, 82, ["VIN_RAW", ("F", "F1", "5A slow 5x20mm", dict(MPN="0218005.MXP", MFR="Littelfuse")), "VIN"])
s.frame(190, 133, 220, 112, "Slow start, and charger voltage check", "Q1 stays off until the supply passes about 10.6V, so a charger that only gives 5V or 9V never sees the large capacitors.\nIt then turns on over about 35 ms, and R80 holds it on until about 7V, so a weak supply can't leave it half on and hot.\nL3 keeps the converters' switching noise off the supply wires.")
s.chip("PMOS_DPAK", r("Q"), "SQD50P06-15L", 240, 173, {"3": "VIN", "1": "Q1_GATE", "2": via("Q1_OUT", COIL("L3"), "V15")}, "Package_TO_SOT_SMD:TO-252-2", MPN="SQD50P06-15L_GE3", MFR="Vishay", JLC="C3281500")
s.column(300, 157, ["VIN", R("470k 1%"), "Q1_GATE", R("220k 1%"), "Q1_PULL"]); s.column(330, 157, ["VIN", C("1u 50V X7R"), "Q1_GATE", C("47n 50V X7R"), "Q1_OUT"])
s.column(362, 157, ["VIN", ("ZENER", r("D"), "9.1V 0.37W", dict(MPN="BZT52C9V1-7-F", MFR="Diodes Inc", fp="Diode_SMD:D_SOD-123", JLC="C260913")), "ON_REF", R("3.9k 1%"), "ON_BASE", R("3.3k 1%"), "GND"]); s.column(385, 157, ["Q1_OUT", smd("R", "R80", "33.2k 1%"), "ON_BASE"])
npn(s, 300, 225, "ON_BASE", "Q1_PULL", "GND")
s.frame(10, 133, 175, 80, "15V rail", "Feeds both converters.")
s.column(40, 156, ["V15", R("4.7k 1% 1206"), "LED_15V", ("LED", r("D"), "Green 3mm", dict(MPN="WP710A10SGD", MFR="Kingbright")), "GND"]); s.note(26, 198, "Lit when 15V is good. Also drains the capacitors.")
s.column(90, 156, ["V15", R("62k 1%"), "VSW_SENSE", R("10k 1%"), "GND"]); s.column(140, 156, ["VSW_SENSE", C("100n 50V X7R"), "GND"]); s.note(100, 198, "To the ESP32. 15V reads 2.08V, 20V reads 2.78V.")
s.frame(10, 218, 175, 45, "Test points"); tp(s, 40, 242, ["VIN", "V15", "GND", "+3V3"])

# ---------------------------------------------------------------- 2 5V supply
s = Sheet(D, "2-logic-supply", "2 5V supply", 3)
s.frame(10, 10, 400, 125, "5V converter", "The factory solders this block, except C6, C8 and C9. 3A part, loaded to 2.4A at most.")
buck(s, 128, 50, "V15", "SW5", "5", ("C60", "C61", "C62"), "R90", "100k 1%", "EN_5"); s.column(92, 82, ["V15", smd("R", "R94", "330k 1%"), "EN_5", smd("R", "R95", "68k 1%"), "GND"]); s.note(24, 88, "Starts at about 7V, so the output\ncan't overshoot while V15 rises.")
s.column(24, 32, ["V15", BULK(), "GND"]); s.column(48, 32, ["V15", smd("C", r("C"), "10u 50V X5R"), "GND"]); s.column(72, 32, ["V15", smd("C", "C59", "10u 50V X5R"), "GND"])
s.column(205, 80, ["SW5", CATCH(), "GND"])
s.column(230, 32, ["SW5", COIL(), "5V_RAW", smd("R", r("R"), "11k 1%"), "FB5", smd("R", r("R"), "2k 1%"), "GND"])
s.column(270, 40, ["5V_RAW", BULK(), "GND"]); s.column(300, 40, ["5V_RAW", BULK(), "GND"]); s.column(330, 40, ["5V_RAW", smd("C", r("C"), "22u 25V X5R"), "GND"]); s.column(360, 40, ["5V_RAW", smd("C", "C63", "22u 25V X5R"), "GND"])
s.note(262, 88, "Output 5.2V: 0.8V x (1 + 11k / 2k)\nLAYOUT: C7, C59 and D4 right at U1, in a small loop. Keep FB5 and\nCOMP5 short and away from SW5. U1's pad needs copper for its heat.\nC6, C8 and C9 hold the voltage up through peaks and faults.")
s.frame(10, 140, 400, 105, "5V electronic fuse", "Cuts off if the converter ever fails high (6.3V) and limits current to 1.2A. D5 stops the ESP32 board's own USB port feeding back into this board.")
efuse(s, 90, 185, {"4": "5V_RAW", "3": "UVLO5", "8": "OVP5", "5": "5V_FUSED", "6": "NC", "7": via("ILIM5", smd("R", r("R"), "750 1%"), "GND"), "2": via("SS5", C("100n 50V X7R"), "GND")})
s.column(165, 165, ["5V_RAW", smd("C", "C70", "100n 50V X7R"), "GND"]); s.column(195, 165, ["5V_RAW", R("27k 1%"), "UVLO5", R("10k 1%"), "GND"]); s.column(245, 165, ["5V_RAW", R("42.2k 1%"), "OVP5", R("10k 1%"), "GND"])
s.column(290, 165, ["+5V", SCHOTTKY(), "5V_FUSED"])
s.column(335, 165, ["+5V", BULK(), "GND"]); s.column(365, 165, ["+5V", C("1u 50V X7R"), "GND"])
tp(s, 300, 228, ["5V_RAW", "+5V", "GND"]); s.note(20, 215, "On above 4.4V, off above 6.3V. Current limit about 1.2A. Retries by itself after a fault.")

# ---------------------------------------------------------------- 3 blower
s = Sheet(D, "3-blower-supply", "3 Blower supply and safety cutoff", 4)
s.frame(10, 10, 400, 122, "Blower converter, 4.8 to 11.5V", "The PWM signal pulls the output down: 0V gives 11.5V, 3.3V gives 4.8V. The factory solders U3 and its small parts.")
buck(s, 124, 50, "V15", "SWB", "B", ("C65", "C66", "C67"), "R91", "180k 1%", "EN_B"); s.column(88, 82, ["V15", smd("R", "R92", "330k 1%"), "EN_B", smd("R", "R93", "47k 1%"), "GND"]); s.note(78, 122, "Blower stops below 9V, so a weak charger can't pull the rest down.")
s.column(22, 32, ["V15", BULK(), "GND"]); s.column(44, 32, ["V15", smd("C", r("C"), "10u 50V X5R"), "GND"]); s.column(66, 32, ["V15", smd("C", "C64", "10u 50V X5R"), "GND"])
s.column(196, 82, ["SWB", CATCH(), "GND"])
s.column(205, 30, ["SWB", COIL(), "BLW_RAW", R("10k 0.1%"), "FBB", R("1k 0.1%"), "GND"]); s.column(222, 82, ["FBB", smd("R", "R97", "7.5k 1%"), "GND"])
s.column(240, 30, ["BLW_VSET", R("2.49k 0.1%"), "VSET_FILT", R("2.49k 0.1%"), "FBB"]); s.column(268, 30, ["VSET_FILT", C("1u 50V X7R"), "GND"])
s.column(300, 34, ["BLW_RAW", BULK(), "GND"]); s.column(328, 34, ["BLW_RAW", BULK(), "GND"]); s.column(272, 82, ["BLW_RAW", smd("C", r("C"), "22u 25V X5R"), "GND"]); s.column(300, 82, ["BLW_RAW", smd("C", "C68", "22u 25V X5R"), "GND"]); s.column(328, 82, ["BLW_RAW", R("4.7k 1% 1206"), "GND"])
s.column(370, 34, ["BLOWER+", R("39k 1%"), "BLW_V_ADC", R("10k 1%"), "GND"]); s.column(370, 82, ["BLW_V_ADC", C("100n 50V X7R"), "GND"]); s.note(345, 74, "RJ45 pin 5 reading")
s.note(17, 82, "LAYOUT: C16, C64 and D6 right at U3,\nin a small loop. Keep FBB and COMPB\nshort and away from SWB. U3's pad\nneeds copper for its heat.\nC18 and C19 limit how fast pin 5\nrises if U3 fails.")
s.frame(10, 137, 207, 142, "Blower electronic fuse", "Stops the blower on overvoltage (12.6V), a short, or when the safety logic says so.\nAfter a short it retries by itself until the firmware turns BLW_EN off.")
efuse(s, 62, 185, {"4": "BLW_RAW", "3": "BLW_ON", "8": "OVPB", "5": "BLOWER+", "6": "BLW_FAULT", "7": via("ILIMB", smd("R", r("R"), "510 1%"), "GND"), "2": via("SSB", C("100n 50V X7R"), "GND")})
s.column(120, 162, ["BLW_RAW", smd("C", "C71", "100n 50V X7R"), "GND"]); s.column(145, 162, ["BLW_RAW", R("100k 0.1%"), "OVPB", R("10k 0.1%"), "OVPB_LO", smd("R", "R79", "510 1%"), "GND"]); s.column(188, 162, ["+3V3", R("10k 1%"), "BLW_FAULT"])
s.column(35, 226, ["BLOWER+", CLAMP(), "GND"]); s.column(65, 226, ["BLOWER+", SCHOTTKY(), "GND"]); s.column(95, 226, ["BLOWER+", C("1u 50V X7R"), "GND"]); s.column(120, 226, ["BLOWER+", R("10k 1%"), "GND"])
s.note(17, 262, "LAYOUT: wide copper at U4's pins for heat. D8 and its\n1u capacitor sit right at its output.\nCurrent limit about 1.7A.")
s.frame(218, 137, 192, 113, "Keeps the damper port off if the firmware stops", "Each heartbeat restarts a 0.33 second timer. If heartbeats stop, the timer runs out.\nThe blower and servo each need the timer and their own enable signal.")
s.chip("74HC123", r("U"), "CD74HC123M", 262, 190, {"1": "GND", "2": "HEARTBEAT", "3": "+3V3", "9": "+3V3", "10": "GND", "11": "GND", "8": "GND", "16": "+3V3", "15": "WDT_RC", "14": "GND", "13": "ARMED", "4": "NC", "7": "NC", "6": "NC", "5": "NC", "12": "NC"}, "Package_SO:SOIC-16_3.9x9.9mm_P1.27mm", MPN="CD74HC123M96", MFR="TI", JLC="C133784")
s.chip("74HC08", r("U"), "74HC08D", 356, 190, {"1": "ARMED", "2": "BLW_EN", "4": "ARMED", "5": "SERVO_EN", "9": "GND", "10": "GND", "12": "GND", "13": "GND", "7": "GND", "14": "+3V3", "3": "BLW_ON", "6": "SERVO_ON", "8": "NC", "11": "NC"}, "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", MPN="74HC08D,653", MFR="Nexperia", JLC="C5593")
for i, it in enumerate((["+3V3", R("150k 1%"), "WDT_RC"], ["WDT_RC", C("4.7u 50V X7R"), "GND"], ["+3V3", ("DS", r("D"), "1N4148W", dict(MPN="1N4148W-7-F", MFR="Diodes Inc or any", fp="Diode_SMD:D_SOD-123", JLC="C81598")), "WDT_RC"], ["HEARTBEAT", R("10k 1%"), "GND"], ["BLW_EN", R("10k 1%"), "GND"], ["BLW_ON", R("4.7k 1%"), "GND"], ["+3V3", C("100n 50V X7R"), "GND"], ["+3V3", C("100n 50V X7R"), "GND"])): s.column(236 + i * 21, 226, it)

# ---------------------------------------------------------------- 4 damper port
s = Sheet(D, "4-damper-port", "4 Damper port (RJ45)", 5)
s.frame(10, 10, 180, 150, "RJ45", "Same pins as the original HeaterMeter dampers. NOT ETHERNET.")
s.chip("RJ45_8P8C", "J2", "RJ45, no magnetics", 75, 60, {"1": "FAN_PWM_OUT", "2": "RJ45_SPARE", "3": "SERVO_5V", "4": "CABLE_GND", "5": "BLOWER+", "6": "SERVO_OUT", "7": "TACH_IN", "8": "CABLE_GND", "SH": "GND"}, "Connector_RJ:RJ45_Amphenol_RJHSE5380", MPN="RJHSE-5380", MFR="Amphenol")
for y, a, b, ref in ((28, "BLOWER+", "RJ45_SPARE", "R201"), (68, "FAN_PWM_OUT", "CABLE_GND", "R202")): s.column(114, y, [a, ("R", ref, "0R 2A link DNP", dict(fp="Resistor_SMD:R_1206_3216Metric_Pad1.30x1.75mm_HandSolder")), b])
s.column(155, 28, ["CABLE_GND", ("R", "R200", "0.05R 1% 1W", dict(MPN="WSL2512R0500FEA", MFR="Vishay", fp="Resistor_SMD:R_2512_6332Metric", JLC="C413486")), "GND"]); s.column(155, 68, ["CABLE_GND", R("1k 1%"), "BLW_I_ADC", C("100n 50V X7R"), "GND"])
for i, net in enumerate(("FAN_PWM_OUT", "RJ45_SPARE", "SERVO_OUT", "TACH_IN")): s.column(30 + i * 28, 104, [net, ESDS() if net == "RJ45_SPARE" else ESD(), "GND"])
s.note(136, 102, "R200 measures all current that\nreturns through the cable:\n0.05V per amp.")
s.note(17, 137, "R201 and R202 are NOT FITTED. They are a reserve for a later cable: R201 puts blower + on pin 2 as well,\nR202 puts ground on pin 1. Never fit them with an RDTC damper, or R202 with a 4-wire fan.\nEach contact is rated 1.5A, the same as the largest blower.")
s.frame(195, 10, 215, 150, "Servo power electronic fuse", "Limits the servo to 1A. D14 blocks the blower's 12V if the cable shorts pins 3 and 5.")
efuse(s, 250, 60, {"4": "5V_RAW", "3": "SERVO_ON", "8": "OVPS", "5": "SERVO_FUSED", "6": "SERVO_FLT", "7": via("ILIMS", smd("R", r("R"), "910 1%"), "GND"), "2": via("SSS", C("100n 50V X7R"), "GND")})
s.column(305, 35, ["5V_RAW", smd("C", "C72", "100n 50V X7R"), "GND"]); s.column(330, 35, ["5V_RAW", R("42.2k 1%"), "OVPS", R("10k 1%"), "GND"]); s.column(360, 35, ["SERVO_EN", R("10k 1%"), "GND"]); s.column(360, 70, ["SERVO_ON", R("4.7k 1%"), "GND"]); s.column(385, 35, ["+3V3", R("10k 1%"), "SERVO_FLT", R("1k 1%"), "SERVO_FAULT"])
s.column(215, 104, ["SERVO_5V", SCHOTTKY(), "SERVO_FUSED"]); s.column(245, 104, ["SERVO_5V", BULK(), "GND"]); s.column(275, 104, ["SERVO_5V", CLAMP(), "GND"]); s.column(305, 104, ["SERVO_5V", SCHOTTKY(), "GND"])
s.note(200, 137, "LAYOUT: copper and holes under U7's pad. Like U4, it retries by itself.")
s.frame(10, 165, 195, 108, "Servo signal", "5V signal as on the original. The 1.2k resistor and clamp survive 12V on pin 6.")
s.chip("74AHCT125", r("U"), "SN74AHCT125D", 60, 210, {"2": "SERVO_SIG", "1": "GND", "5": "GND", "4": "+5V", "9": "GND", "10": "+5V", "12": "GND", "13": "+5V", "7": "GND", "14": "+5V", "3": via("SERVO_BUF", R("100 1%"), "SERVO_CLAMP"), "6": "NC", "8": "NC", "11": "NC"}, "Package_SO:SOIC-14_3.9x8.7mm_P1.27mm", MPN="SN74AHCT125DR", MFR="TI", JLC="C155176")
s.column(140, 205, ["+5V", SIG(), "SERVO_CLAMP", SIG(), "GND"]); s.column(183, 185, ["SERVO_CLAMP", R("1.2k 1% 1206"), "SERVO_OUT"]); s.column(165, 210, ["SERVO_SIG", R("10k 1%"), "GND"]); s.column(172, 240, ["+5V", C("100n 50V X7R"), "GND"]); s.column(115, 235, ["SERVO_CLAMP", C("1n 50V C0G"), "GND"])
s.frame(210, 165, 200, 85, "4-wire fan speed control and speed reading", "Fan PWM is off in version 1. Q4 limits a short to about 8mA. The tach input survives 12V.")
nmos(s, 240, 190, "FAN_GATE", "FAN_DRAIN", "FAN_SENSE"); s.column(358, 218, ["FAN_PWM_OUT", smd("R", "R96", "47 1%"), "FAN_DRAIN", smd("C", "C69", "330p 50V C0G"), "GND"]); npn(s, 290, 190, "FAN_SENSE", "FAN_GATE", "GND")
s.column(225, 206, ["FAN_PWM", R("1k 1%"), "FAN_GATE", R("10k 1%"), "GND"]); s.column(260, 206, ["FAN_SENSE", R("82 1%"), "GND"])
s.column(330, 184, ["+3V3", R("10k 1%"), "TACH_IN", R("22k 1%"), "TACH_CLAMP", R("1k 1%"), "TACH"]); s.column(300, 206, ["TACH", C("1n 50V C0G"), "GND"]); s.column(375, 184, ["+3V3", SIG(), "TACH_CLAMP", SIG(), "GND"])

# ---------------------------------------------------------------- 5 probes
s = Sheet(D, "5-probes", "5 Probes", 6)
s.frame(10, 10, 400, 118, "Thermistor probes", "Same 10k pull-up as the v4.3. Any voltage that reaches a jack is held off by the clamp and the 2.2k resistor.")
names = (("PIT", "Pit probe"), ("FOOD1", "Food 1"), ("FOOD2", "Food 2"), ("FOOD3", "Food 3"))
for i, (net, t) in enumerate(names):
    x = 14 + i * 98
    s.chip("JACK_2.5MM", f"J{3 + i}", t, x + 31, 40, {"2": f"{net}_JACK", "1": "GND", "3": "NC"}, "hm:SameSky_MJ1-2502", MPN="MJ1-2502", MFR="Same Sky (CUI)")
    s.column(x + 24, 66, ["+3V3A", R("10k 0.1%"), f"{net}_JACK", R("2.2k 1%"), f"{net}_ADC"]); s.column(x + 60, 60, [f"{net}_JACK", ESD(), "GND"]); s.column(x + 60, 92, [f"{net}_ADC", C("100n 50V X7R"), "GND"])
s.frame(10, 133, 200, 142, "Thermocouple pit probe, type K", "The converter reads the probe directly: about 0.2C per step. RT1 measures the socket's own temperature (cold junction).\nWorks with grounded-tip probes. R59 pulls an unplugged probe far out of range, so the firmware can tell.")
s.chip("TC_JACK_K", "J7", "Type K miniature socket", 60, 170, {"1": "TC_P", "2": "TC_N"}, "hm:Omega_PCC-SMP", MPN="PCC-SMP-K-5", MFR="Omega")
s.chip("TERMINAL_2", "J9", "Bare wires, optional DNP", 145, 170, {"1": "TC_P", "2": "TC_N"}, "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal", MPN="1715721", MFR="Phoenix Contact")
s.column(35, 198, ["TC_P", R("2.2k 1%"), "TC_FP"]); s.column(60, 198, ["TC_N", R("2.2k 1%"), "TC_FN"]); s.column(85, 198, ["TC_N", R("1M 1%"), "GND"]); s.column(110, 198, ["+3V3A", R("10M 1%"), "TC_P"])
s.column(145, 194, ["+3V3A", R("32.4k 1%"), "CJ_ADC", ("NTC", "RT1", "10k 1% NTC", dict(MPN="B57861S0103F040", MFR="TDK EPCOS")), "GND"]); s.column(180, 194, ["CJ_ADC", C("100n 50V X7R"), "GND"])
s.column(35, 236, ["TC_FP", C("1u 50V X7R"), "TC_FN"]); s.column(60, 236, ["TC_FP", C("100n 50V X7R"), "GND"]); s.column(85, 236, ["TC_FN", C("100n 50V X7R"), "GND"])
s.column(120, 236, ["TC_P", ESD(), "GND"]); s.column(150, 236, ["TC_N", ESD(), "GND"])
s.note(17, 264, "LAYOUT: RT1 touches the back of J7. Keep both away from anything warm.")
s.frame(215, 133, 195, 116, "Analog to digital converters", "The factory solders both chips. The first one matches the breadboard wiring.")
ads = lambda x, a, ad: s.chip("ADS1115", r("U"), "ADS1115", x, 175, {**dict(zip(("4", "5", "6", "7"), a)), "8": "+3V3A", "3": "GND", "10": "SCL", "9": "SDA", "1": ad, "2": "NC"}, "Package_SO:VSSOP-10_3x3mm_P0.5mm", MPN="ADS1115IDGSR", MFR="TI", JLC="C37593")
ads(260, ("PIT_ADC", "FOOD1_ADC", "FOOD2_ADC", "+3V3A"), "GND"); s.note(243, 153, "Address 0x48")
ads(355, ("TC_FP", "TC_FN", "FOOD3_ADC", "BLW_I_ADC"), "+3V3A"); s.note(338, 153, "Address 0x49")
s.column(232, 215, ["+3V3", R("10 1%"), "+3V3A"]); s.column(262, 215, ["+3V3A", SMALL(), "GND"]); s.column(290, 215, ["+3V3A", smd("C", r("C"), "100n 50V X7R"), "GND"]); s.column(315, 215, ["+3V3A", smd("C", "C58", "100n 50V X7R"), "GND"])
s.column(340, 215, ["+3V3", R("4.7k 1%"), "SDA"]); s.column(365, 215, ["+3V3", R("4.7k 1%"), "SCL"])

# ---------------------------------------------------------------- 6 ESP32 and panel
s = Sheet(D, "6-esp32-panel", "6 ESP32 board, screen and buttons", 7)
s.frame(10, 10, 165, 145, "ESP32-S3-DevKitC-1, plugged into two 22-pin sockets", "Firmware loads through its own USB port or over Wi-Fi. Any current version fits: N16R8 or N32R16V.")
use = {"4": "BTN_L", "5": "BTN_R", "6": "BTN_U", "7": "BTN_D", "15": "TACH", "16": "FAN_PWM", "17": "BLW_FAULT", "18": "SERVO_FAULT", "8": "SDA", "9": "SCL", "10": "CJ_ADC", "11": "SERVO_SIG", "12": "BLW_VSET", "13": "BLW_EN", "14": "HEARTBEAT", "1": "VSW_SENSE", "2": "BLW_V_ADC", "41": "PANEL_SDA", "42": "PANEL_SCL", "40": "BUZZER", "21": "SERVO_EN", "3V3": "+3V3", "5V": "+5V", "G": "GND"}
s.chip("ESP32-S3-DevKitC-1", r("U"), "ESP32-S3-DevKitC-1-N16R8", 90, 85, {str(i + 1): use.get(p, "NC") for i, p in enumerate(j1 + j3)}, "hm:ESP32-S3-DevKitC-1_sockets", MPN="ESP32-S3-DevKitC-1-N16R8", MFR="Espressif")
s.note(17, 146, "HEAT: its 3.3V regulator is the warmest part in normal use. Leave air space over it.\nA nonstop radio test would overheat it.")
s.frame(180, 10, 230, 145, "Screen bus, separate from the probe bus", "A wet or shorted screen can't stop the probe readings. Q5 and Q6 shift 3.3V signals to the screen's 5V.")
for i, k in enumerate(("SDA", "SCL")):
    nmos(s, 225 + i * 95, 45, "+3V3", f"{k}_5V", f"PANEL_{k}")
    s.column(200 + i * 95, 65, ["+3V3", R("4.7k 1%"), f"PANEL_{k}"]); s.column(235 + i * 95, 65, ["PANEL_5V", R("4.7k 1%"), f"{k}_5V"])
s.column(205, 105, ["5V_FUSED", ("PTC", "F2", "0.5A resettable", dict(MPN="MF-NSMF050-2", MFR="Bourns", fp="Fuse:Fuse_1206_3216Metric", JLC="C75464")), "PANEL_5V"]); s.note(190, 96, "Screen power, taken ahead of D5:\nthe screen needs 4.5V or more"); s.column(230, 105, ["PANEL_5V", SMALL(), "GND"])
nmos(s, 272, 120, "BUZ_GATE", "BUZZER_N", "GND"); s.note(250, 105, "Buzzer driver (passive piezo)")
s.column(312, 105, ["BUZZER", R("1k 1%"), "BUZ_GATE", R("10k 1%"), "GND"]); s.column(338, 105, ["PANEL_5V", R("1k 1%"), "BUZZER_N"])
s.chip("BUZZER", "BZ1", "4kHz piezo", 378, 120, {"1": "PANEL_5V", "2": "BUZZER_N"}, "Buzzer_Beeper:Buzzer_TDK_PS1240P02BT_D12.2mm_H6.5mm", MPN="PS1240P02BT", MFR="TDK")
s.frame(10, 160, 165, 118, "Buttons, on the front", "Strong pull-ups resist damp. Series resistors protect the ESP32.")
for i, k in enumerate("LRUD"):
    s.column(26 + i * 37, 181, ["+3V3", R("3.3k 1%"), f"SW_{k}", R("10k 1%"), f"BTN_{k}", C("100n 50V X7R"), "GND"])
    s.chip("BUTTON", f"SW{i + 1}", ("Left", "Right", "Up", "Down")[i], 34 + i * 38, 248, {"1": f"SW_{k}", "2": "GND"}, "hm:ESwitch_TL6300", MPN="TL6300AF260QP", MFR="E-Switch")
s.frame(180, 160, 230, 118, "Screen, on the front", "Wired like the common I2C screen adapters, address 0x27. The firmware must use GPIO 41 and 42 for it, and GPIO 40 for the buzzer.")
s.chip("PCF8574", "U13", "PCF8574", 228, 205, {"14": "SCL_5V", "15": "SDA_5V", "1": "PANEL_5V", "2": "PANEL_5V", "3": "PANEL_5V", "13": "NC", "8": "GND", "16": "PANEL_5V", "4": "LCD_RS", "5": "LCD_RW", "6": "LCD_E", "7": "LCD_LIGHT", "9": "LCD_D4", "10": "LCD_D5", "11": "LCD_D6", "12": "LCD_D7"}, "Package_SO:SOIC-16W_7.5x10.3mm_P1.27mm", MPN="PCF8574DWR", MFR="TI", JLC="C2652271")
s.chip("LCD_16x2", "DS1", "16x2 screen, 5V", 322, 205, {"1": "GND", "2": "PANEL_5V", "3": "LCD_V0", "4": "LCD_RS", "5": "LCD_RW", "6": "LCD_E", "7": "NC", "8": "NC", "9": "NC", "10": "NC", "11": "LCD_D4", "12": "LCD_D5", "13": "LCD_D6", "14": "LCD_D7", "15": "PANEL_5V", "16": "LCD_LIGHT_N"}, "hm:LCD_16x2_80x36mm", MPN="NHD-0216K1Z-FSW-FBW-L", MFR="Newhaven Display")
nmos(s, 375, 185, "LCD_LIGHT", "LCD_LIGHT_N", "GND"); s.note(355, 168, "Screen light switch")
s.chip("TRIMMER", "RV1", "10k contrast", 375, 215, {"1": "PANEL_5V", "3": "GND", "2": "LCD_V0"}, "Potentiometer_THT:Potentiometer_Bourns_3386P_Vertical", MPN="3386P-1-103LF", MFR="Bourns")
s.column(205, 240, ["PANEL_5V", smd("C", "C74", "100n 50V X7R"), "GND"]); s.column(235, 240, ["PANEL_5V", smd("C", "C75", "10u 25V X5R"), "GND"])

# nets driven only through passive parts need a flag for the rule check
flags = {"1-power-input": ["VIN", "V15", "GND", "VBUS"], "4-damper-port": ["CABLE_GND"], "2-logic-supply": ["5V_RAW", "+5V"], "3-blower-supply": ["BLW_RAW"], "5-probes": ["+3V3A"], "6-esp32-panel": ["PANEL_5V"]}
for sh in D.sheets:
    for i, net in enumerate(flags.get(sh.name, [])):
        x, y = 170.18 + i * 25.4, 269.24; sh.symbol("PWR_FLAG", f"#FLG{sh.page}{i}", "PWR_FLAG", (x, y), 0, valpos=(0, -2.5, ""), hideref=True, quiet=True); sh.wire((x, y), (x + 7.62, y)); sh.label(net, (x + 7.62, y), 0)

EXTRAS = ((2, "for F1", "Clip for a 5x20mm fuse, on the board", "01110501Z", "Littelfuse"), (2, "for U11", "1x22 socket, 2.54mm", "PPTC221LFBN-RC", "Sullins"), (1, "for DS1", "1x16 pin header, 2.54mm, 11.6mm pins", "PRPC016SAAN-RC", "Sullins"), (4, "for DS1", "M2 nylon standoff, 6mm long, threaded both ends, with two screws", "", "any"),)
if __name__ == "__main__":
    D.write(OUT, "2026-12-31", "D-draft", [(25, 18, "HeaterMeter ESP32", 5, True), (25, 28, "Draft for review. Nothing here has been built or tested. Written by tools/make_schematic.py; design notes are in ../README.md.", 2, False),
        (25, 190, "One board. The screen, the four buttons and the green light are on the front. Everything else is on the back, where the board factory solders all surface mount parts. Builders then solder the through-hole parts by hand.", 2.2, False),
        (25, 200, "Rail names\nVBUS: USB-C connector\nVIN_RAW: the same after U12's switch. Can be 5V before 15V is agreed, or if the charger has no 15V\nVIN: after the main fuse\nV15: the same after slow-start switch Q1\n5V_RAW: 5V converter output, before its electronic fuse\n+5V: ESP32 board, screen and logic, about 4.7V after diode D5\n+3V3: made by the ESP32 board\n+3V3A: filtered 3.3V for the probes\nBLW_RAW: blower converter output, before its electronic fuse\nBLOWER+: RJ45 pin 5\nCABLE_GND: RJ45 ground pins, ahead of current sensing resistor R200", 1.8, False)])
    json.dump({k: sorted(map(list, v)) for k, v in D.want.items()}, open(sys.argv[1], "w"), indent=0) if len(sys.argv) > 1 else None
    groups = {}
    for ref, (sym, val, foot, fields, sheet) in D.parts.items(): groups.setdefault((fields.get("MPN") or val, fields.get("MFR", ""), foot, fields.get("JLC", "")), []).append((ref, val))
    # exact part number that Digi-Key and Mouser list, for the generic parts that JLCPCB stocks under another maker's number
    ohms = lambda m: (lambda v: f"{v:g}R" if v < 1e3 else f"{v / 1e3:g}K" if v < 1e6 else f"{v / 1e6:g}M")(int(m[1]) * (.1 if m[2] == "J" else 10 ** int(m[2])))
    us = lambda mpn: {"0603B103K500NT": "CL10B103KB8NNNC", "1206B475K500NT": "CL31B475KBHNNNE", "MMBT3904": "MMBT3904LT1G", "TD03G2491BT": "RT0603BRD072K49L", "1206W4F1201T5E": "RC1206FR-071K2L", "1206W4F4701T5E": "RC1206FR-074K7L"}.get(mpn) or (lambda m: "RC0603FR-07" + (lambda s: s[:-1].replace(".", s[-1]) if "." in s else s)(ohms(m)) + "L" if m else mpn)(re.match(r"0603WAF(\d{3})([\dJ])T5E", mpn))
    with open(f"{OUT}/bom.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["Qty", "References", "Value", "Part number", "Maker", "Footprint", "Soldered by", "JLCPCB part", "Digi-Key or Mouser part number"])
        for (mpn, mfr, foot, jlc), refs in groups.items():
            if foot.startswith("TestPoint"): continue          # bare pads, nothing to buy
            dnp = "DNP" in refs[0][1]; real = bool(mfr); w.writerow([len(refs), " ".join(r for r, _ in refs), " / ".join(dict.fromkeys(v for _, v in refs)), mpn if real else "", mfr, foot, "Not fitted" if dnp else "Factory" if jlc else "Builder", jlc, us(mpn) if real else ""])
        for row in EXTRAS: w.writerow([*row, "", "Builder", "", row[3]])
    print(len(D.parts), "parts,", len(D.want), "nets")
