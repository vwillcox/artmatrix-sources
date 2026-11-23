#!/usr/bin/env bash
# Builds build/rock_clock: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and vec.py's viper code becomes machine code), plus __init__.py, the settings
# page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/rock_clock
mkdir -p build/rock_clock
for src in rock_clock/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/rock_clock/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/rock_clock/$name.mpy" "$src" || exit 1
  fi
done
cp rock_clock/config.html rock_clock/package.json rock_clock/thumbnail.png build/rock_clock/
ls -l build/rock_clock
du -sb build/rock_clock
