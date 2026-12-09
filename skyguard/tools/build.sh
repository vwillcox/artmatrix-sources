#!/usr/bin/env bash
# Builds build/skyguard: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and the viper kernels in vec.py and planet.py become machine code), plus
# __init__.py, the settings page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/skyguard
mkdir -p build/skyguard
for src in skyguard/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/skyguard/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/skyguard/$name.mpy" "$src" || exit 1
  fi
done
cp skyguard/config.html skyguard/package.json skyguard/thumbnail.png build/skyguard/
ls -l build/skyguard
du -sb build/skyguard
