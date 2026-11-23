#!/usr/bin/env bash
# Builds build/delve: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and vec.py's viper code becomes machine code), plus __init__.py, the settings
# page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/delve
mkdir -p build/delve
for src in delve/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/delve/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/delve/$name.mpy" "$src" || exit 1
  fi
done
cp delve/config.html delve/package.json delve/thumbnail.png build/delve/
ls -l build/delve
du -sb build/delve
