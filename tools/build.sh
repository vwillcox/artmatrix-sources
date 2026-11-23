#!/usr/bin/env bash
# Builds build/coast_road: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and vec.py's viper code becomes machine code), plus __init__.py, the settings
# page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/coast_road
mkdir -p build/coast_road
for src in coast_road/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/coast_road/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/coast_road/$name.mpy" "$src" || exit 1
  fi
done
cp coast_road/config.html coast_road/package.json coast_road/thumbnail.png build/coast_road/
ls -l build/coast_road
du -sb build/coast_road
