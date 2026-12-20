#!/usr/bin/env bash
# Builds build/weather_scenes: every .py compiled to .mpy for the board's Cortex-M33 (import
# takes ~0.4 s instead of ~2 s), plus the other files package.json lists. Runs here only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/weather_scenes
mkdir -p build/weather_scenes
for f in weather_scenes/*.py; do
  name=$(basename "$f" .py)
  uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/weather_scenes/$name.mpy" "$f" || exit 1
done
for f in $(python3 -c 'import json; [print(s) for _, s in json.load(open("weather_scenes/package.json"))["urls"]]'); do
  case "$f" in *.py) ;; *) cp "weather_scenes/$f" build/weather_scenes/ ;; esac
done
cp weather_scenes/package.json build/weather_scenes/
ls build/weather_scenes
du -sb build/weather_scenes
