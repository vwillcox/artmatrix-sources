#!/usr/bin/env bash
# Builds build/advent_calendar: every module compiled to .mpy for the board's Cortex-M33
# (quick to import, and the viper kernels become machine code), plus the settings page and
# package.json. The pictures and films aren't here: they go on the SD card (tools/sd-copy.sh).
cd "$(dirname "$0")/.." || exit 1
rm -rf build/advent_calendar
mkdir -p build/advent_calendar
for src in advent_calendar/*.py; do
  name=$(basename "$src" .py)
  uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/advent_calendar/$name.mpy" "$src" || exit 1
done
cp advent_calendar/config.html advent_calendar/package.json build/advent_calendar/ 2>/dev/null
[ -f advent_calendar/thumbnail.png ] && cp advent_calendar/thumbnail.png build/advent_calendar/
ls build/advent_calendar
du -cb build/advent_calendar/* | tail -1
