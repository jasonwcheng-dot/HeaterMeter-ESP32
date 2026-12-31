#!/usr/bin/env python3
"""Writes the daughter board schematic into the folder above. Run: python3 make_schematic.py"""
import csv, json, os, sys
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
L.two("PTC", "F", '(rectangle (start -0.7 2.54) (end 0.7 -2.54) (stroke (width 0.2) (type default)) (fill (type none)))' + line((-1.4, -1.9), (-1.4, -1.2), (1.4, 1.6)))
L.two("DS", "D", LEAD + line((-1.1, -1.1), (1.1, -1.1), (0, 0.9), (-1.1, -1.1)) + line((-1.5, 0.5), (-1.1, 0.9), (1.1, 0.9), (1.5, 1.3)))  # pin 1 = cathode, on top
L.two("TVS", "D", LEAD + line((-1.1, -1.1), (1.1, -1.1), (0, 0.9), (-1.1, -1.1)) + line((-1.5, 0.5), (-1.1, 0.9), (1.1, 0.9), (1.5, 1.3)))
for n, up in (("GND", False), ("+5V", True), ("+3V3", True), ("+3V3A", True), ("VBUS", True), ("PWR_FLAG", True)): L.power(n, up)
L.syms["PWR_FLAG"] = L.syms["PWR_FLAG"].replace("pin power_in", "pin power_out").replace('"#PWR"', '"#FLG"')

L.chip("USB_C_16P", [], [("A4,A9,B4,B9", "VBUS", PA), ("A5", "CC1", B), ("B5", "CC2", B), ("A6,B6", "D+", B), ("A7,B7", "D-", B), ("A8", "SBU1", B), ("B8", "SBU2", B), ("A1,A12,B1,B12", "GND", PA), ("S1", "SHIELD", PA)], 8)
# As in KiCad's footprint, pads 20, 23, 32 and 34 also cover pins 21-22, 24-25, 33 and 35.
L.chip("TPS25730AD", [("23", "VBUS_IN", PI), ("32", "VBUS", PI), ("28", "CC1", B), ("29", "CC2", B), ("38", "VIN_3V3", PA), ("8", "I2Ct_SDA", I), ("9", "I2Ct_SCL", I), ("27", "PD5VMAX", I), ("26,36", "RESERVED", I), ("11,12,14,16,17,31,34,39", "GND", PI), ("15,30,40", "DRAIN", PA)],
       [("20", "PPHV", PO), ("1", "LDO_3V3", PO), ("4", "LDO_1V5", PO), ("2", "ADCIN1", I), ("3", "ADCIN2", I), ("5", "ADCIN3", I), ("7", "ADCIN4", I), ("18", "~{FAULT_IN}", I), ("19", "~{SINK_EN}", OC), ("6", "CAP_MIS", OC), ("37", "PLUG_EVENT", OC), ("10", "DBG_ACC", OC), ("13", "PLUG_FLIP", OC)], 14)
L.chip("TPD2S703-Q1", [("2", "VD+", B), ("1", "VD-", B), ("5", "~{EN}", I), ("6", "MODE", I), ("3", "GND", PI)], [("9", "D+", B), ("10", "D-", B), ("7", "VPWR", PI), ("8", "VREF", PI), ("4", "~{FLT}", OC)], 10)
L.chip("TVS2200", [("4,5,6", "IN", PA)], [("1,2,3,7", "GND", PI)], 8)
L.chip("LM61430-Q1", [("8,12", "VIN", PI), ("7", "EN", I), ("2", "VCC", PO), ("6", "RT", PA), ("1", "BIAS", PI), ("3", "AGND", PI), ("9,11", "PGND", PI)], [("14", "CBOOT", PA), ("13", "RBOOT", PA), ("10", "SW", PO), ("4", "FB", I), ("5", "PGOOD", OC)], 10)
L.chip("TPS25940-Q1", [("9,10,11,12,13", "IN", PI), ("14", "EN/UVLO", I), ("15", "OVP", I), ("1", "DEVSLP", I), ("3", "PGTH", I), ("16,21", "GND", PI)], [("4,5,6,7,8", "OUT", PO), ("20", "~{FLT}", OC), ("2", "PGOOD", OC), ("19", "IMON", PA), ("17", "ILIM", PA), ("18", "dVdT", PA)], 10)
L.chip("TPS3431-Q1", [("1", "VDD", PI), ("3", "EN", I), ("5", "SET1", I), ("6", "WDI", I), ("4,9", "GND", PI)], [("7", "~{WDO}", OC), ("8", "ENOUT", OC), ("2", "CWD", I)], 10)
L.chip("LVC1G175-Q1", [("3", "D", I), ("1", "CLK", I), ("6", "~{CLR}", I)], [("5", "VCC", PI), ("4", "Q", O), ("2", "GND", PI)], 8)
L.chip("LVC1G08-Q1", [("1", "A", I), ("2", "B", I)], [("5", "VCC", PI), ("4", "Y", O), ("3", "GND", PI)], 10)
L.chip("AHCT1G125-Q1", [("2", "A", I), ("1", "~{OE}", I)], [("5", "VCC", PI), ("4", "Y", O), ("3", "GND", PI)], 8)
L.chip("ADS1115-Q1", [("4", "AIN0", I), ("5", "AIN1", I), ("6", "AIN2", I), ("7", "AIN3", I)], [("8", "VDD", PI), ("10", "SCL", I), ("9", "SDA", B), ("1", "ADDR", I), ("2", "ALERT", OC), ("3", "GND", PI)], 9)
L.chip("AD8495CRMZ", [("8", "+IN", I), ("1", "-IN", I), ("2", "REF", I), ("4", "NC", NCP)], [("7", "+Vs", PI), ("6", "OUT", O), ("5", "SENSE", I), ("3", "-Vs", PI)], 9)
L.chip("ESD2CAN24-Q1", [("1", "IO1", PA), ("2", "IO2", PA)], [("3", "GND", PA)], 7)
L.chip("BAT54S", [("3", "COM", PA)], [("2", "K", PA), ("1", "A", PA)], 9)
L.chip("RJ45_8P8C", [("1", "1/Fan-PWM", PA), ("2", "2/Unused", PA), ("3", "3/Servo-5V", PA), ("4", "4/Ground", PA), ("5", "5/Blower+", PA), ("6", "6/Servo-signal", PA), ("7", "7/Tach", PA), ("8", "8/Servo-ground", PA), ("SH", "Shield", PA)], [], 12)
L.chip("JACK_2.5MM", [("2", "Tip", PA), ("1", "Sleeve", PA), ("3", "Switch", PA)], [], 7)
L.chip("TC_JACK_K", [("1", "+yellow", PA), ("2", "-red", PA)], [], 8)
L.chip("NMOS_GSD", [("1", "G", I)], [("3", "D", PA), ("2", "S", PA)], 6)
L.chip("PMOS_SGD", [("1,2,3", "S", PA), ("4", "G", I)], [("5", "D", PA)], 7)
L.chip("NPN_BEC", [("1", "B", I)], [("3", "C", PA), ("2", "E", PA)], 6)
j1 = "3V3 3V3 RST 4 5 6 7 15 16 17 18 8 3 46 9 10 11 12 13 14 5V G".split(); j3 = "G TX RX 1 2 42 41 40 39 38 37 36 35 0 45 48 47 21 20 19 G G".split()
nm = lambda s: {"3V3": "3V3", "5V": "5V", "G": "GND", "RST": "RST", "TX": "TX/43", "RX": "RX/44", "19": "19/USB_D-", "20": "20/USB_D+"}.get(s, "GPIO" + s)
L.chip("ESP32-S3-DevKitC-1", [(str(i + 1), nm(s), {"3V3": PO if i == 0 else PA, "5V": PI, "G": PI}.get(s, B)) for i, s in enumerate(j1)], [(str(i + 23), nm(s), PA if s == "G" else B) for i, s in enumerate(j3)], 18)
L.chip("PANEL_2x7", [("1", "+5V", PA), ("3", "Buzzer-", PA), ("5", "GND", PA), ("7", "SDA_5V", PA), ("9", "GND", PA), ("11", "Left", PA), ("13", "Up", PA)], [("2", "Buzzer+", PA), ("4", "GND", PA), ("6", "GND", PA), ("8", "SCL_5V", PA), ("10", "GND", PA), ("12", "Right", PA), ("14", "Down", PA)], 12)
L.chip("TPS2553-Q1", [("1", "IN", PI), ("3", "EN", I), ("2", "GND", PI)], [("6", "OUT", PO), ("4", "~{FAULT}", OC), ("5", "ILIM", PA)], 10)
L.chip("TESTPOINT", [("1", "TP", PA)], [], 4)

D = Design("heatermeter-daughter", "HeaterMeter ESP32 daughter board", L, {"GND": 0, "+5V": 1, "+3V3": 1, "+3V3A": 1, "VBUS": 1})
def fp(kind, val):
    if kind == "R": return "Resistor_SMD:R_1206_3216Metric" if "0.5W" in val else "Resistor_SMD:R_0603_1608Metric"
    if kind == "C": return "Capacitor_SMD:C_1210_3225Metric" if val.startswith(("22u", "4.7u 50", "2.2u 50", "10u 50")) else "Capacitor_SMD:C_0805_2012Metric" if val.startswith(("10u", "4.7u", "1u 50")) else "Capacitor_SMD:C_0603_1608Metric"
    return {"L": "Inductor_SMD:L_Coilcraft_XAL6060-XXX", "FB": "Inductor_SMD:L_0603_1608Metric", "F": "Fuse:Fuse_1206_3216Metric", "PTC": "Fuse:Fuse_1206_3216Metric", "CP": "Capacitor_SMD:CP_Elec_6.3x7.7" if val.startswith("100u") else "Capacitor_SMD:CP_Elec_6.3x5.8", "DS": "Diode_SMD:D_SMB", "TVS": "Diode_SMD:D_SMB"}[kind]
D.fp = fp
n = {}
def r(p): n[p] = n.get(p, 0) + 1; return f"{p}{n[p]}"
R = lambda v: ("R", r("R"), v)
C = lambda v: ("C", r("C"), v)
BULK = lambda: ("CP", r("C"), "100u 25V", dict(MPN="EEH-ZC1E101XP", MFR="Panasonic"))   # absorbs the surge if a converter switch fails short
via = lambda net, part, far: [net, (*part[:3], far, *part[3:])]
SOT23, SOT235, SOT236 = "Package_TO_SOT_SMD:SOT-23", "Package_TO_SOT_SMD:SOT-23-5", "Package_TO_SOT_SMD:SOT-23-6"
def esd(s, x, y, a, b):
    s.chip("ESD2CAN24-Q1", r("D"), "ESD2CAN24-Q1", x, y, {"1": a, "2": b, "3": "GND"}, SOT23, MPN="ESD2CAN24DBZRQ1", MFR="TI")
def efuse(s, x, y, part, nets, mpn):
    s.chip("TPS25940-Q1", r("U"), part, x, y, {"1": "GND", "2": "NC", "3": "GND", "16": "GND", **nets}, "hm:TI_RVC0020A_WQFN-20_3x4mm", MPN=mpn, MFR="TI")
def buck(s, x, y, vin, en, sw, boot, vcc, fb):
    s.chip("LM61430-Q1", r("U"), "LM61430-Q1", x, y, {"8": vin, "7": en, "2": vcc, "6": via(boot.replace("BOOT", "RT"), R("33.2k 1%"), "GND"), "1": "GND", "3": "GND", "9": "GND", "14": via(boot, C("100n 50V X7R"), sw), "13": boot, "10": sw, "4": fb, "5": "NC"}, "hm:TI_RJR0014A_VQFN-HR-14_4x3.5mm", MPN="LM61430AASQRJRRQ1", MFR="TI")
def tp(s, x, y, nets):
    for i, t in enumerate(nets): s.chip("TESTPOINT", r("TP"), t.replace("+", ""), x + i * 30.48, y, {"1": t}, "TestPoint:TestPoint_Pad_D1.5mm")

# ---------------------------------------------------------------- 1 USB-C
s = Sheet(D, "1-usb-power", "1 USB-C input", 2)
s.frame(10, 10, 125, 112, "USB-C connector", "Charger power and firmware loading share this port.")
s.chip("USB_C_16P", "J1", "USB-C, USB 2.0", 40, 66, {"A4": via("VBUS_CONN", ("F", "F1", "5A 32V", dict(MPN="0440005.WRA", MFR="Littelfuse")), "VBUS"), "A5": "CC1", "B5": "CC2", "A6": "USB_CONN_P", "A7": "USB_CONN_N", "A8": "NC", "B8": "NC", "A1": "GND", "S1": "GND"}, "Connector_USB:USB_C_Receptacle_GCT_USB4105-xx-A_16P_TopMnt_Horizontal", MPN="USB4105-GF-A", MFR="GCT")
s.frame(140, 10, 270, 112, "15V request", "Resistors tell the chip to ask for 15V at 2A or more. With any other charger the blower stays off.")
s.chip("TPS25730AD", "U1", "TPS25730AD", 195, 73, {"23": "VBUS", "32": "VBUS", "28": "CC1", "29": "CC2", "38": "GND", "8": "GND", "9": "GND", "27": "GND", "26": "GND", "11": "GND", "15": "PD_DRAIN", "20": "VSW", "1": "LDO_3V3", "4": "LDO_1V5", "2": "ADCIN1", "3": "ADCIN2", "5": "ADCIN3", "7": "ADCIN4", "18": via("FAULT_IN", R("10k 1%"), "LDO_3V3"), "19": "NC", "6": "NC", "37": "NC", "10": "NC", "13": "NC"}, "Package_DFN_QFN:Texas_REF0038A_WQFN-38-2EP_6x4mm_P0.4", MPN="TPS25730ADREFR", MFR="TI")
for i, (low, what) in enumerate((("2.32k 0.1%", "min 15V"), ("4.32k 0.1%", "max 15V"), ("1.21k 0.1%", "needs 2A"), ("499 0.1%", "limit 3A"))):
    x = 272 + i * 34; s.column(x, 46, ["LDO_3V3", R("10k 0.1%"), f"ADCIN{i + 1}", R(low), "GND"]); s.note(x - 4, 82, f"ADCIN{i + 1}: {what}")
s.frame(10, 127, 200, 80, "Input protection and capacitors", "The TVS clamps spikes and D2 clamps reverse voltage. Capacitance on VBUS stays under the 10uF USB limit. The rest is behind Q1 or U1.")
s.chip("TVS2200", "D1", "TVS2200", 45, 162, {"4": "VBUS", "1": "GND"}, "Package_SON:WSON-6-1EP_2x2mm_P0.65mm_EP1x1.6mm", MPN="TVS2200DRVR", MFR="TI")
n["D"] = 1; n["U"] = 1
s.column(80, 152, ["VBUS", ("DS", r("D"), "40V 3A Schottky", dict(MPN="B340B-13-F", MFR="Diodes Inc")), "GND"])
s.column(112, 152, ["VBUS", C("1u 50V X7R"), "GND"])
s.column(138, 152, ["LDO_3V3", C("10u 16V X7R"), "GND"]); s.column(162, 152, ["LDO_1V5", C("10u 16V X7R"), "GND"])
s.column(186, 152, ["VSW", ("CP", r("C"), "47u 35V", dict(MPN="EEH-ZC1V470P", MFR="Panasonic")), "GND"])
s.frame(215, 127, 195, 80, "CC and data line protection", "U2 disconnects the data lines if water or a bad plug shorts them to the 15V supply.")
esd(s, 240, 157, "CC1", "CC2")
s.column(272, 150, ["CC1", C("330p 50V C0G"), "GND"]); s.column(292, 150, ["CC2", C("330p 50V C0G"), "GND"])
s.chip("TPD2S703-Q1", r("U"), "TPD2S703-Q1", 350, 165, {"2": "USB_CONN_P", "1": "USB_CONN_N", "5": "GND", "6": "GND", "3": "GND", "9": "USB_DP", "10": "USB_DN", "7": "+5V", "8": "+3V3", "4": "NC"}, "Package_SO:VSSOP-10_3x3mm_P0.5mm", MPN="TPD2S703QDGSRQ1", MFR="TI")
s.column(236, 178, ["+5V", C("4.7u 16V X7R"), "GND"]); s.column(258, 178, ["+3V3", C("1u 25V X7R"), "GND"])
s.frame(10, 212, 200, 62, "Input voltage reading", "Tells the firmware whether 15V is present. 15V reads 2.08V; 20V would read 2.78V.")
s.column(60, 228, ["VSW", R("62k 1%"), "VSW_SENSE", R("10k 1%"), "GND"]); s.column(110, 240, ["VSW_SENSE", C("100n 50V X7R"), "GND"])
s.frame(215, 212, 195, 36, "Test points")
tp(s, 240, 240, ["VBUS", "VSW", "GND", "+3V3"])
s.note(12, 280, "Net VBUS is before the 15V switch (about 5V from any charger, 15V from a suitable one). Net VSW is after it.")

# ---------------------------------------------------------------- 2 5V supply
s = Sheet(D, "2-logic-supply", "2 5V supply", 3)
s.frame(10, 10, 260, 125, "5V converter", "Runs from VBUS, before the 15V switch, so the screen and probes work on any USB-C source.")
buck(s, 75, 65, "VIN5", "VIN5", "SW5", "BOOT5", "VCC5", "FB5")
s.column(140, 40, ["SW5", ("L", r("L"), "10uH 7A", dict(MPN="XAL6060-103MEC", MFR="Coilcraft")), "5V_RAW", R("40.2k 1%"), "FB5", R("10k 1%"), "GND"])
for i in range(4): s.column(166 + i * 20, 40, ["5V_RAW", C("22u 25V X7R"), "GND"])
s.column(248, 40, ["5V_RAW", BULK(), "GND"])
s.column(28, 100, ["VIN5", C("10u 50V X7R"), "GND"]); s.column(50, 100, ["VIN5", C("10u 50V X7R"), "GND"]); s.column(72, 100, ["VIN5", C("100n 50V X7R"), "GND"]); s.column(94, 100, ["VIN5", C("100n 50V X7R"), "GND"]); s.column(116, 100, ["VCC5", C("1u 25V X7R"), "GND"])
s.note(142, 105, "Place all VIN5 capacitors within a few mm of U3,\nwith one 100n at each VIN and PGND pair.\nLAYOUT, HEAT: wide copper and vias at VIN, PGND and SW.")
s.note(182, 75, "Output 5.02V: 1.0V x (1 + 40.2k / 10k)")
s.frame(275, 10, 135, 125, "Input soft start", "Q1 turns on over a few milliseconds. USB sees less than its\n10uF limit at plug-in, and U3 still gets the 20uF it needs.")
s.chip("PMOS_SGD", r("Q"), "DMP4025SFGQ", 325, 48, {"1": "VBUS", "4": "VIN5_GATE", "5": "VIN5"}, "Package_SON:Diodes_PowerDI3333-8", MPN="DMP4025SFGQ-7", MFR="Diodes Inc")
s.column(295, 80, ["VBUS", R("100k 1%"), "VIN5_GATE", R("22k 1%"), "GND"]); s.column(325, 80, ["VBUS", C("220n 50V X7R"), "VIN5_GATE", C("10n 50V X7R"), "VIN5"])
s.column(355, 80, ["VBUS", C("4.7u 50V X7R"), "GND"]); s.column(380, 80, ["VBUS", R("10k 1% 0.5W"), "GND"]); s.note(368, 102, "Bleeds VBUS\nafter unplugging")
s.frame(10, 140, 400, 105, "5V electronic fuse", "Cuts off if the converter ever fails high (5.9V), limits current to 1.2A, and stops the ESP32 board's own USB port feeding back into this board.")
efuse(s, 90, 190, "TPS25940A-Q1", {"9": "5V_RAW", "14": "UVLO5", "15": "OVP5", "4": "+5V", "20": "NC", "19": via("IMON5", R("10k 1%"), "GND"), "17": via("ILIM5", R("75k 1%"), "GND"), "18": via("DVDT5", C("10n 50V X7R"), "GND")}, "TPS25940AQRVCRQ1")
s.column(195, 165, ["5V_RAW", R("29.4k 1%"), "UVLO5", R("10k 1%"), "GND"]); s.column(245, 165, ["5V_RAW", R("49.9k 1%"), "OVP5", R("10k 1%"), "GND"]); s.column(290, 165, ["5V_RAW", C("100n 50V X7R"), "GND"])
s.column(340, 185, ["+5V", C("22u 25V X7R"), "GND"]); s.column(365, 185, ["+5V", C("22u 25V X7R"), "GND"])
tp(s, 325, 228, ["5V_RAW", "+5V", "GND"])
s.note(320, 160, "On above 3.9V, off above 5.9V\nCurrent limit = 89 / 75k = 1.2A\nRetries by itself after a fault")

# ---------------------------------------------------------------- 3 blower
s = Sheet(D, "3-blower-supply", "3 Blower supply and safety cutoff", 4)
s.frame(10, 10, 400, 122, "Blower converter, 4.3 to 11.7V", "Low resistor values keep damp from shifting the voltage. The PWM signal pulls the output down: 0V gives 11.7V, 3.3V gives 4.3V.")
buck(s, 65, 62, "VSW", "BLW_UVLO", "SWB", "BOOTB", "VCCB", "FBB")
s.column(130, 38, ["SWB", ("L", r("L"), "15uH 6A", dict(MPN="XAL6060-153MEC", MFR="Coilcraft")), "BLW_RAW", R("10k 0.1%"), "FBB", R("1.18k 0.1%"), "GND"])
s.column(180, 38, ["BLW_VSET", R("2.21k 0.1%"), "VSET_FILT", R("2.21k 0.1%"), "FBB"]); s.column(214, 38, ["VSET_FILT", C("1u 25V X7R"), "GND"])
for i in range(4): s.column(238 + i * 18, 38, ["BLW_RAW", C("22u 25V X7R"), "GND"])
s.column(309, 38, ["BLW_RAW", BULK(), "GND"]); s.column(309, 82, ["BLW_RAW", BULK(), "GND"]); s.column(285, 82, ["BLW_RAW", R("4.7k 1% 0.5W"), "GND"])
s.column(340, 38, ["VSW", R("95.3k 0.1%"), "BLW_UVLO", R("10k 0.1%"), "GND"]); s.note(330, 82, "Starts above 13.3V")
s.column(375, 38, ["BLOWER+", R("39k 1%"), "BLW_V_ADC", R("10k 1%"), "GND"]); s.note(362, 82, "RJ45 pin 5 reading, 12V = 2.45V")
s.column(30, 98, ["VSW", C("10u 50V X7R"), "GND"]); s.column(52, 98, ["VSW", C("100n 50V X7R"), "GND"]); s.column(74, 98, ["VSW", C("100n 50V X7R"), "GND"]); s.column(96, 98, ["VCCB", C("1u 25V X7R"), "GND"]); s.note(118, 104, "One 100n at each VIN and PGND pair.\nLAYOUT, HEAT: wide copper and vias at VIN, PGND and SW.\nThe 22uF and 100uF capacitors keep pin 5 under 13.5V if U5 fails.")
s.column(250, 98, ["BLW_V_ADC", C("100n 50V X7R"), "GND"])
s.frame(10, 137, 207, 142, "Blower electronic fuse", "Stops the blower on overvoltage (12.8V), a short, or when the safety logic says so.\nFirmware turns BLW_EN off after a fault.")
efuse(s, 62, 185, "TPS25940L-Q1", {"9": "BLW_RAW", "14": "BLW_ON", "15": "OVPB", "4": "BLOWER+", "20": "BLW_FAULT", "19": "CABLE_IMON", "17": via("ILIMB", R("49.9k 1%"), "GND"), "18": via("DVDTB", C("47n 50V X7R"), "GND")}, "TPS25940LQRVCRQ1")
s.column(133, 162, ["BLW_RAW", R("118k 0.1%"), "OVPB", R("10k 0.1%"), "GND"]); s.column(163, 162, ["BLW_RAW", C("1u 50V X7R"), "GND"])
s.column(190, 162, ["+3V3", R("10k 1%"), "BLW_FAULT"]); s.column(35, 226, ["BLOWER+", ("TVS", r("D"), "SMBJ13A", dict(MPN="SMBJ13A-Q", MFR="Bourns or Littelfuse")), "GND"])
s.column(68, 226, ["BLOWER+", ("DS", r("D"), "40V 3A Schottky", dict(MPN="B340B-13-F", MFR="Diodes Inc")), "GND"]); s.column(105, 226, ["BLOWER+", C("1u 50V X7R"), "GND"]); s.column(130, 226, ["BLOWER+", R("10k 1%"), "GND"])
s.column(160, 226, ["CABLE_IMON", R("15k 1%"), "GND"]); s.column(188, 220, ["CABLE_IMON", R("10k 1%"), "BLW_I_ADC", C("100n 50V X7R"), "GND"])
s.note(17, 262, "LAYOUT, HEAT: U6 gets hot in a cable fault, then shuts\nitself off. Put copper and vias under its pad, and place\nD5 and its 1u capacitor right at its output.")
s.note(148, 262, "Current limit = 89 / 49.9k = 1.8A\nReading = 0.78V per amp of blower\nplus servo: the current in RJ45 pin 4")
s.frame(218, 137, 192, 113, "Keeps the damper port off if the firmware stops", "A heartbeat sets the flip-flop. If heartbeats stop, the watchdog clears it within 0.25 seconds.\nThe blower and servo each need the flip-flop and their own enable signal.")
s.chip("TPS3431-Q1", r("U"), "TPS3431-Q1", 262, 175, {"1": "+3V3", "3": "+3V3", "5": "+3V3", "6": "HEARTBEAT", "4": "GND", "7": "WDT_CLR", "8": "WDT_CLR", "2": via("CWD", R("10k 1%"), "+3V3")}, "Package_SON:VSON-8-1EP_3x3mm_P0.65mm_EP1.65x2.4mm", MPN="TPS3431SQDRBRQ1", MFR="TI")
s.chip("LVC1G175-Q1", r("U"), "SN74LVC1G175B-Q1", 356, 170, {"3": "+3V3", "1": "HEARTBEAT", "6": "WDT_CLR", "5": "+3V3", "4": "ARMED", "2": "GND"}, SOT236, MPN="CLVC1G175BDBVRQ1", MFR="TI")
s.chip("LVC1G08-Q1", r("U"), "SN74LVC1G08-Q1", 356, 204, {"1": "ARMED", "2": "BLW_EN", "5": "+3V3", "4": "BLW_ON", "3": "GND"}, SOT235, MPN="SN74LVC1G08QDBVRQ1", MFR="TI")
s.chip("LVC1G08-Q1", r("U"), "SN74LVC1G08-Q1", 262, 208, {"1": "ARMED", "2": "SERVO_EN", "5": "+3V3", "4": "SERVO_ON", "3": "GND"}, SOT235, MPN="SN74LVC1G08QDBVRQ1", MFR="TI")
for i, it in enumerate((["+3V3", R("2.2k 1%"), "WDT_CLR"], ["HEARTBEAT", R("10k 1%"), "GND"], ["BLW_EN", R("10k 1%"), "GND"], ["BLW_ON", R("4.7k 1%"), "GND"], ["+3V3", C("100n 50V X7R"), "GND"], ["+3V3", C("100n 50V X7R"), "GND"], ["+3V3", C("100n 50V X7R"), "GND"], ["+3V3", C("100n 50V X7R"), "GND"])): s.column(236 + i * 21, 228, it)

# ---------------------------------------------------------------- 4 damper port
s = Sheet(D, "4-damper-port", "4 Damper port (RJ45)", 5)
s.frame(10, 10, 130, 130, "RJ45", "Same pins as the original HeaterMeter dampers. NOT ETHERNET.")
s.chip("RJ45_8P8C", "J2", "RJ45, no magnetics", 90, 65, {"1": "FAN_PWM_OUT", "2": "RJ45_SPARE", "3": "SERVO_5V", "4": "GND", "5": "BLOWER+", "6": "SERVO_OUT", "7": "TACH_IN", "8": "GND", "SH": "GND"}, "Connector_RJ:RJ45_Amphenol_RJHSE5380", MPN="RJHSE-5380", MFR="Amphenol")
for y, a, b, ref in ((28, "BLOWER+", "RJ45_SPARE", "R201"), (68, "FAN_PWM_OUT", "GND", "R202")):
    s.column(114, y, [a, ("R", ref, "0R 2A DNP", dict(fp="Resistor_SMD:R_1206_3216Metric", MPN="CRCW12060000Z0EAHP", MFR="Vishay")), b])
s.note(17, 98, "R201 and R202 are NOT FITTED. They are a reserve for a later cable:\nR201 puts blower + on pin 2 as well, R202 puts ground on pin 1.\nNever fit them with an RDTC damper, or with a 4-wire fan on pin 1.")
s.note(17, 130, "Each contact is rated 1.5A, the same as the largest blower.\nWith old dampers pin 4 also carries the servo current.")
esd(s, 45, 115, "FAN_PWM_OUT", "RJ45_SPARE"); esd(s, 100, 115, "SERVO_OUT", "TACH_IN")
s.frame(145, 10, 265, 130, "Servo power electronic fuse", "Limits the servo to 1A. Its current reading adds to the blower's. Blocks the blower's 12V if the cable shorts pins 3 and 5.")
efuse(s, 210, 60, "TPS25940L-Q1", {"9": "5V_RAW", "14": "SERVO_ON", "15": "OVPS", "4": "SERVO_5V", "20": "SERVO_FLT", "19": via("IMONS", R("0R"), "CABLE_IMON"), "17": via("ILIMS", R("88.7k 1%"), "GND"), "18": via("DVDTS", C("10n 50V X7R"), "GND")}, "TPS25940LQRVCRQ1")
s.note(282, 118, "LAYOUT, HEAT: U11 gets hot when a servo stalls, then shuts itself off.\nPut copper and vias under its pad.")
s.column(300, 35, ["5V_RAW", R("49.9k 1%"), "OVPS", R("10k 1%"), "GND"]); s.column(335, 35, ["5V_RAW", C("100n 50V X7R"), "GND"]); s.column(355, 35, ["SERVO_EN", R("10k 1%"), "GND"]); s.column(278, 100, ["SERVO_ON", R("4.7k 1%"), "GND"]); s.column(378, 35, ["+3V3", R("10k 1%"), "SERVO_FLT", R("1k 1%"), "SERVO_FAULT"])
s.column(170, 100, ["SERVO_5V", C("22u 25V X7R"), "GND"]); s.column(195, 100, ["SERVO_5V", C("22u 25V X7R"), "GND"]); s.column(220, 100, ["SERVO_5V", ("TVS", r("D"), "SMBJ13A", dict(MPN="SMBJ13A-Q", MFR="Bourns or Littelfuse")), "GND"])
s.column(250, 100, ["SERVO_5V", ("DS", r("D"), "40V 3A Schottky", dict(MPN="B340B-13-F", MFR="Diodes Inc")), "GND"])
s.frame(10, 145, 195, 125, "Servo signal", "5V signal as on the original. The 1k resistor and clamp survive 12V on pin 6.")
s.chip("AHCT1G125-Q1", r("U"), "SN74AHCT1G125-Q1", 55, 180, {"2": "SERVO_SIG", "1": "GND", "5": "+5V", "4": via("SERVO_BUF", R("100 1%"), "SERVO_CLAMP"), "3": "GND"}, SOT235, MPN="CAHCT1G125QDBVRQ1", MFR="TI")
s.chip("BAT54S", r("D"), "BAT54S", 150, 180, {"3": "SERVO_CLAMP", "2": "+5V", "1": "GND"}, SOT23, MPN="BAT54S-7-F", MFR="Diodes Inc")
s.column(45, 215, ["SERVO_CLAMP", R("1k 1% 0.5W"), "SERVO_OUT"]); s.column(85, 215, ["SERVO_SIG", R("10k 1%"), "GND"]); s.column(115, 215, ["+5V", C("100n 50V X7R"), "GND"])
s.frame(210, 145, 200, 105, "4-wire fan speed control and speed reading", "Fan PWM is off in version 1. Q3 limits a short to 9mA. The tach input survives 12V.")
s.chip("NMOS_GSD", r("Q"), "BSS138", 250, 180, {"1": "FAN_GATE", "3": "FAN_PWM_OUT", "2": "FAN_SENSE"}, SOT23, MPN="BSS138Q-7-F", MFR="Diodes Inc")
s.chip("NPN_BEC", r("Q"), "MMBT3904", 320, 180, {"1": "FAN_SENSE", "3": "FAN_GATE", "2": "GND"}, SOT23, MPN="MMBT3904-7-F", MFR="Diodes Inc")
s.column(225, 208, ["FAN_PWM", R("1k 1%"), "FAN_GATE", R("10k 1%"), "GND"]); s.column(260, 208, ["FAN_SENSE", R("82 1%"), "GND"])
s.column(290, 202, ["+3V3", R("10k 1%"), "TACH_IN", R("47k 1%"), "TACH_CLAMP", R("1k 1%"), "TACH"]); s.column(325, 208, ["TACH", C("1n 50V C0G"), "GND"])
s.chip("BAT54S", r("D"), "BAT54S", 375, 222, {"3": "TACH_CLAMP", "2": "+3V3", "1": "GND"}, SOT23, MPN="BAT54S-7-F", MFR="Diodes Inc")

# ---------------------------------------------------------------- 5 probes
s = Sheet(D, "5-probes", "5 Probes", 6)
s.frame(10, 10, 400, 118, "Thermistor probes", "Same 10k pull-up as the v4.3. Any voltage that reaches a jack is held off by the ESD part and the 2.2k resistor.")
names = (("PIT", "Pit probe"), ("FOOD1", "Food 1"), ("FOOD2", "Food 2"), ("FOOD3", "Food 3"))
for i, (net, t) in enumerate(names):
    x = 14 + i * 98
    s.chip("JACK_2.5MM", f"J{3 + i}", t, x + 31, 40, {"2": f"{net}_JACK", "1": "GND", "3": "NC"}, "hm:CUI_MJ1-2503A", MPN="MJ1-2503A", MFR="Same Sky (CUI)")
    s.column(x + 24, 66, ["+3V3A", R("10k 0.1%"), f"{net}_JACK", R("2.2k 1%"), f"{net}_ADC"]); s.column(x + 72, 70, [f"{net}_ADC", C("100n 50V X7R"), "GND"])
esd(s, 60, 115, "PIT_JACK", "FOOD1_JACK"); esd(s, 255, 115, "FOOD2_JACK", "FOOD3_JACK")
s.frame(10, 133, 200, 140, "Thermocouple pit probe, type K", "1M to ground suits probes with a grounded tip. An unplugged probe reads far too high.")
s.chip("TC_JACK_K", "J7", "Type K miniature socket", 60, 165, {"1": "TC_P", "2": "TC_N"}, "hm:Omega_PCC-SMP", MPN="PCC-SMP-K", MFR="Omega")
s.chip("AD8495CRMZ", r("U"), "AD8495CRMZ", 145, 172, {"8": via("TC_FP", R("10k 1%"), "TC_P"), "1": via("TC_FN", R("10k 1%"), "TC_N"), "2": "GND", "4": "NC", "7": "+3V3A", "6": "TC_OUT", "5": "TC_OUT", "3": "GND"}, "Package_SO:MSOP-8_3x3mm_P0.65mm", MPN="AD8495CRMZ", MFR="Analog Devices")
s.column(30, 200, ["TC_N", R("1M 1%"), "GND"]); s.column(55, 200, ["TC_FP", C("1n 50V C0G"), "GND"]); s.column(85, 200, ["TC_FN", C("1n 50V C0G"), "GND"]); s.column(115, 200, ["TC_FP", C("10n 50V X7R"), "TC_FN"])
s.column(145, 200, ["TC_OUT", R("1k 1%"), "TC_ADC", C("100n 50V X7R"), "GND"]); s.column(180, 200, ["+3V3A", C("100n 50V X7R"), "GND"])
esd(s, 60, 255, "TC_P", "TC_N")
s.frame(215, 133, 195, 116, "Analog to digital converters", "The first one matches the breadboard wiring.")
ads = lambda x, a, ad: s.chip("ADS1115-Q1", r("U"), "ADS1115-Q1", x, 175, {**dict(zip("4567", a)), "8": "+3V3A", "10": "SCL", "9": "SDA", "1": ad, "2": "NC", "3": "GND"}, "Package_SO:VSSOP-10_3x3mm_P0.5mm", MPN="ADS1115BQDGSRQ1", MFR="TI")
ads(260, ("PIT_ADC", "FOOD1_ADC", "FOOD2_ADC", "+3V3A"), "GND"); s.note(243, 153, "Address 0x48")
ads(355, ("FOOD3_ADC", "TC_ADC", "BLW_V_ADC", "BLW_I_ADC"), "+3V3A"); s.note(338, 153, "Address 0x49")
s.column(232, 215, ["+3V3", ("FB", "FB1", "600R 0.5A"), "+3V3A"])
for i, v in enumerate(("10u 16V X7R", "100n 50V X7R", "100n 50V X7R")): s.column(262 + i * 24, 215, ["+3V3A", C(v), "GND"])
s.column(340, 215, ["+3V3", R("2.2k 1%"), "SDA"]); s.column(365, 215, ["+3V3", R("2.2k 1%"), "SCL"])

# ---------------------------------------------------------------- 6 ESP32 and panel
s = Sheet(D, "6-esp32-panel", "6 ESP32 board and front panel", 7)
s.frame(10, 10, 165, 145, "ESP32-S3-DevKitC-1, plugged into two 22-pin sockets", "Do not use its own USB ports while this board is powered. N16R8 is the version still made. Its module is rated to 65C ambient.")
use = {"4": "BTN_L", "5": "BTN_R", "6": "BTN_U", "7": "BTN_D", "15": "TACH", "16": "FAN_PWM", "17": "BLW_FAULT", "18": "SERVO_FAULT", "8": "SDA", "9": "SCL", "10": "BUZZER", "11": "SERVO_SIG", "12": "BLW_VSET", "13": "BLW_EN", "14": "HEARTBEAT", "41": "PANEL_FAULT", "42": "PANEL_EN", "1": "VSW_SENSE", "2": "PANEL_SDA", "47": "PANEL_SCL", "21": "SERVO_EN", "20": "USB_DP", "19": "USB_DN", "3V3": "+3V3", "5V": "+5V", "G": "GND"}
s.chip("ESP32-S3-DevKitC-1", r("U"), "ESP32-S3-DevKitC-1-N16R8", 90, 85, {str(i + 1): use.get(p, "NC") for i, p in enumerate(j1 + j3)}, "hm:ESP32-S3-DevKitC-1_sockets", MPN="ESP32-S3-DevKitC-1-N16R8", MFR="Espressif")
s.note(17, 146, "HEAT: its 3.3V regulator reaches about 109C of 125C with normal Wi-Fi and 65C air. Leave air space over it.\nA nonstop radio test would overheat it.")
s.frame(180, 10, 230, 145, "Screen bus, separate from the probe bus", "A wet or shorted screen can't stop the probe readings. Q4 and Q5 shift 3.3V signals to the screen's 5V.")
for i, k in enumerate(("SDA", "SCL")):
    s.chip("NMOS_GSD", r("Q"), "BSS138", 225 + i * 95, 45, {"1": "+3V3", "2": f"PANEL_{k}", "3": f"{k}_5V"}, SOT23, MPN="BSS138Q-7-F", MFR="Diodes Inc")
    s.column(200 + i * 95, 65, ["+3V3", R("4.7k 1%"), f"PANEL_{k}"]); s.column(235 + i * 95, 65, ["PANEL_5V", R("4.7k 1%"), f"{k}_5V"])
s.chip("TPS2553-Q1", r("U"), "TPS2553-Q1", 215, 118, {"1": "+5V", "3": "PANEL_EN", "2": "GND", "6": "PANEL_5V", "4": "PANEL_FAULT", "5": via("ILIMP", R("75k 1%"), "GND")}, SOT236, MPN="TPS2553QDBVRQ1", MFR="TI"); s.note(196, 100, "Panel power, limited to about 0.35A")
s.column(280, 105, ["PANEL_5V", C("10u 16V X7R"), "GND"]); s.column(190, 128, ["+3V3", R("10k 1%"), "PANEL_EN"]); s.column(258, 128, ["+3V3", R("10k 1%"), "PANEL_FAULT"])
s.chip("NMOS_GSD", r("Q"), "BSS138", 330, 120, {"1": "BUZ_GATE", "3": "BUZZER_N", "2": "GND"}, SOT23, MPN="BSS138Q-7-F", MFR="Diodes Inc"); s.note(305, 105, "Buzzer driver (passive piezo)")
s.column(362, 105, ["BUZZER", R("1k 1%"), "BUZ_GATE", R("10k 1%"), "GND"]); s.column(390, 105, ["PANEL_5V", R("1k 1%"), "BUZZER_N"])
s.frame(10, 160, 270, 115, "Buttons", "Strong pull-ups resist damp. Series resistors and ESD parts protect the ESP32.")
for i, k in enumerate("LRUD"):
    s.column(30 + i * 62, 178, ["+3V3", R("3.3k 1%"), f"SW_{k}", R("10k 1%"), f"BTN_{k}", C("100n 50V X7R"), "GND"])
esd(s, 60, 255, "SW_L", "SW_R"); esd(s, 180, 255, "SW_U", "SW_D")
s.frame(285, 160, 125, 91, "Front panel connector", "Ground pins sit between the 5V pins and the buttons.")
s.chip("PANEL_2x7", "J8", "2x7 header", 350, 198, {"1": "PANEL_5V", "2": "PANEL_5V", "3": "BUZZER_N", "4": "GND", "5": "GND", "6": "GND", "7": "SDA_5V", "8": "SCL_5V", "9": "GND", "10": "GND", "11": "SW_L", "12": "SW_R", "13": "SW_U", "14": "SW_D"}, "Connector_PinHeader_2.54mm:PinHeader_2x07_P2.54mm_Vertical")
esd(s, 320, 237, "SDA_5V", "SCL_5V"); esd(s, 380, 237, "PANEL_5V", "BUZZER_N")

# nets driven only through passive parts need a flag for the rule check
flags = {"1-usb-power": ["VBUS", "GND"], "2-logic-supply": ["5V_RAW", "VIN5"], "3-blower-supply": ["BLW_RAW"], "5-probes": ["+3V3A"]}
for sh in D.sheets:
    for i, net in enumerate(flags.get(sh.name, [])):
        x, y = 220.98 + i * 25.4, 266.7; sh.symbol("PWR_FLAG", f"#FLG{sh.page}{i}", "PWR_FLAG", (x, y), 0, valpos=(0, -2.5, ""), hideref=True, quiet=True); sh.wire((x, y), (x + 7.62, y)); sh.label(net, (x + 7.62, y), 0)

if __name__ == "__main__":
    D.write(OUT, "2026-12-30", "B-draft", [(25, 18, "HeaterMeter ESP32 daughter board", 5, True), (25, 28, "Draft for review. Nothing here has been built or tested. Written by tools/make_schematic.py; design notes are in ../README.md.", 2, False),
        (25, 190, "Power path: USB-C, fuse, then two branches. One feeds the 5V supply for the ESP32, screen and servo. The other passes the 15V switch and feeds the blower supply.", 2.2, False),
        (25, 200, "Rail names\nVBUS: charger voltage, 5V until 15V is agreed\nVSW: 15V, present only with a suitable charger\n5V_RAW: 5V converter output, before its electronic fuse\n+5V: ESP32 board, screen and logic\n+3V3: made by the ESP32 board\n+3V3A: filtered 3.3V for the probes\nBLW_RAW: blower converter output, before its electronic fuse\nBLOWER+: RJ45 pin 5", 1.8, False)])
    json.dump({k: sorted(map(list, v)) for k, v in D.want.items()}, open(sys.argv[1], "w"), indent=0) if len(sys.argv) > 1 else None
    groups = {}
    for ref, (sym, val, foot, fields, sheet) in D.parts.items(): groups.setdefault((val, fields.get("MPN", ""), fields.get("MFR", ""), foot), []).append(ref)
    with open(f"{OUT}/bom.csv", "w", newline="") as fh:
        w = csv.writer(fh); w.writerow(["Qty", "References", "Value", "Part number", "Maker", "Footprint"])
        for (val, mpn, mfr, foot), refs in groups.items(): w.writerow([len(refs), " ".join(refs), val, mpn, mfr, foot])
    print(len(D.parts), "parts,", len(D.want), "nets")
