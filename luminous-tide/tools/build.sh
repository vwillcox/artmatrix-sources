#!/usr/bin/env bash
# Builds build/luminous_tide: every .py compiled to .mpy for the board's Cortex-M33 (a quicker
# import), plus the other files package.json lists. Runs here only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/luminous_tide
mkdir -p build/luminous_tide
for f in luminous_tide/*.py; do
  name=$(basename "$f" .py)
  uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/luminous_tide/$name.mpy" "$f" || exit 1
done
for f in $(python3 -c 'import json; [print(s) for _, s in json.load(open("luminous_tide/package.json"))["urls"]]'); do
  case "$f" in *.py) ;; *) cp "luminous_tide/$f" build/luminous_tide/ ;; esac
done
cp luminous_tide/package.json build/luminous_tide/
ls build/luminous_tide
du -sb build/luminous_tide
