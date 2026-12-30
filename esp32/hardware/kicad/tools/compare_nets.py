"""Compares the netlist KiCad exports with the connections make_schematic.py intended."""
import json, sys, xml.etree.ElementTree as E
want = json.load(open(sys.argv[1])); got = {}
for net in E.parse(sys.argv[2]).iter("net"):
    pins = {(n.get("ref"), n.get("pin")) for n in net.iter("node")}
    if not net.get("name").startswith("unconnected-"): got[net.get("name").split("/")[-1]] = pins
bad = 0
for k in sorted(set(want) | set(got)):
    w, g = {tuple(p) for p in want.get(k, [])}, got.get(k, set())
    if w != g: bad += 1; print("MISMATCH", k, "missing", sorted(w - g), "extra", sorted(g - w))
print(f"{len(want)} nets, {sum(map(len, want.values()))} pins: " + ("all match" if not bad else f"{bad} differ")); sys.exit(bool(bad))
