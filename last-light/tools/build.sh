#!/usr/bin/env bash
# Builds build/last_light: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and vec.py's viper code becomes machine code), plus __init__.py, the settings
# page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/last_light
mkdir -p build/last_light
for src in last_light/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/last_light/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/last_light/$name.mpy" "$src" || exit 1
  fi
done
cp last_light/config.html last_light/package.json last_light/thumbnail.png build/last_light/
ls -l build/last_light
du -sb build/last_light
