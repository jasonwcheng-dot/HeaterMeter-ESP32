#!/bin/bash
# Tests the ESP32 firmware on a PC. Needs bash, g++, timeout (GNU coreutils) and Python 3.
set -e
cd "$(dirname "$0")"
SKETCH=../HeaterMeterESP32
ORIGINAL=../../arduino/heatermeter
OUT=$(mktemp -d)
trap 'rm -rf "$OUT"' EXIT
FLAGS="-std=gnu++17 -g -O1 -w -fsanitize=address,undefined -fno-sanitize=alignment -fno-sanitize-recover=all"
SHARED="grillpid.cpp hmcore.cpp hmmenus.cpp menus.cpp ledmanager.cpp serialxor.cpp"

# The original, unmodified except that the wireless probe radio is switched off
mkdir "$OUT/original"
cp $ORIGINAL/{grillpid,hmcore,hmmenus,menus,ledmanager,serialxor}.cpp $ORIGINAL/*.h "$OUT/original/"
sed -i 's|^#define HEATERMETER_RFM12|//&|' "$OUT/original/hmcore.h"
echo 'TempProbe *firstProbe() { return &probe0; }' >> "$OUT/original/hmcore.cpp"
# Its strings.h hides the system one, so rename it in the copy
mv "$OUT/original/strings.h" "$OUT/original/hmstrings.h"
sed -i 's|"strings.h"|"hmstrings.h"|' "$OUT"/original/*.{h,cpp}

# char is signed on the AVR and unsigned on the ESP32
(cd "$OUT/original" && g++ $FLAGS -fsigned-char -DORIGINAL -I. -I"$OLDPWD/fake_avr" -I"$OLDPWD/fake" $SHARED "$OLDPWD/compare.cpp" "$OLDPWD/fake/fake.cpp" -o "$OUT/compare_original") &
P1=$!
PORT="-funsigned-char -I$SKETCH -Ifake"
g++ $FLAGS $PORT -DHM_ALLOW_INVERT_FAN $(printf "$SKETCH/%s " $SHARED) $SKETCH/{i2clcd,econfig,tone_4khz}.cpp compare.cpp fake/fake.cpp -o "$OUT/compare_port" &
P2=$!
# unsigned long has 32 bits on the ESP32 but 64 on a PC, which would hide a mistake when the clock
# goes back to 0. These two use a copy with the ESP32's size.
mkdir "$OUT/sketch32"
cp -r $SKETCH/*.{cpp,h} fake hardware.cpp faults.cpp websim.cpp board.h "$OUT/sketch32"
sed -i 's/unsigned long\b/uint32_t/g; s/\b\([0-9]\+\)UL\b/\1U/g' "$OUT"/sketch32/{*,fake/*}.{cpp,h}
(cd "$OUT/sketch32" && mkdir o && ls *.cpp fake/*.cpp | xargs -P 4 -I{} bash -c 'g++ '"$FLAGS"' -funsigned-char -I. -Ifake -c {} -o o/$(basename {}).o'
  for t in hardware faults websim; do g++ $FLAGS $(ls o/*.o | grep -v "o/hardware\|o/faults\|o/websim") o/$t.cpp.o -lpthread -o "$OUT/$t"; done) &
P3=$!
wait $P1; wait $P2; wait $P3

echo "== Same behavior as the v4.3 firmware"
timeout 120 "$OUT/compare_original" > "$OUT/original.txt" &
P1=$!
timeout 120 "$OUT/compare_port" > "$OUT/port.txt" &
P2=$!
wait $P1; wait $P2
[ -z "$KEEP" ] || cp "$OUT"/*.txt "$KEEP/"
[ "$(wc -l < "$OUT/original.txt")" -gt 5000 ]
diff "$OUT/original.txt" "$OUT/port.txt" | head -20
cmp -s "$OUT/original.txt" "$OUT/port.txt" && echo "identical: $(wc -l < "$OUT/port.txt") lines of screen and serial output" || { echo "DIFFERENT"; exit 1; }

echo "== ESP32 hardware layer"
timeout 60 "$OUT/hardware" "$OUT/flash" first
timeout 60 "$OUT/hardware" "$OUT/flash" restart
timeout 60 "$OUT/hardware" "$OUT/flash" badflash
timeout 60 "$OUT/hardware" "$OUT/flash2" nohardware

echo "== Blower, servo and safety stops"
# Tests joined by a comma run in turn on the same simulated flash
group() { for t in ${1//,/ }; do timeout 120 "$OUT/faults" "$t" "$OUT/flash-$1" || return 1; done; }
export -f group; export OUT
"$OUT/faults" list | xargs -P 4 -I{} bash -c 'group {}'

echo "== Web server and Wi-Fi"
python3 ../web/build.py --check
web() { timeout 120 python3 web.py "$OUT/websim" "$1"; }
export -f web
python3 web.py "$OUT/websim" list | xargs -P 4 -I{} bash -c 'web {}'
