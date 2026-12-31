#!/bin/bash
# Rebuilds the schematic, runs KiCad's rule check and compares every pin's exported net with the intended one.
set -e
cd "$(dirname "$0")"; CLI=${KICAD_CLI:-kicad-cli}; T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
python3 make_schematic.py "$T/want.json"
cp -r ../*.kicad_* ../sym-lib-table ../fp-lib-table ../hm.pretty "$T/"
$CLI sch export netlist --format kicadxml -o "$T/net.xml" "$T/heatermeter-daughter.kicad_sch" >/dev/null
python3 compare_nets.py "$T/want.json" "$T/net.xml"
$CLI sch erc --severity-all --exit-code-violations -o "${ERC_OUT:-$T/erc.txt}" "$T/heatermeter-daughter.kicad_sch" || { cat "${ERC_OUT:-$T/erc.txt}"; exit 1; }
