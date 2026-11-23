#!/usr/bin/env bash
# Builds build/ridgeline: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and vec.py's viper kernels becomes machine code), plus __init__.py, the settings
# page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/ridgeline
mkdir -p build/ridgeline
for src in ridgeline/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/ridgeline/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/ridgeline/$name.mpy" "$src" || exit 1
  fi
done
cp ridgeline/config.html ridgeline/package.json ridgeline/thumbnail.png build/ridgeline/
ls -l build/ridgeline
du -sb build/ridgeline
