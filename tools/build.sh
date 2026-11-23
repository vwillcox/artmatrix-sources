#!/usr/bin/env bash
# Builds build/vortex: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and vec.py's viper code becomes machine code), plus __init__.py, the settings
# page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/vortex
mkdir -p build/vortex
for src in vortex/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/vortex/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/vortex/$name.mpy" "$src" || exit 1
  fi
done
cp vortex/config.html vortex/package.json vortex/thumbnail.png build/vortex/
ls -l build/vortex
du -sb build/vortex
