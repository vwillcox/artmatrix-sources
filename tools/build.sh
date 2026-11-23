#!/usr/bin/env bash
# Builds build/starlane: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and wire.py's viper code becomes machine code), plus __init__.py, the settings
# page, package.json and the thumbnail.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/starlane
mkdir -p build/starlane
for src in starlane/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/starlane/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/starlane/$name.mpy" "$src" || exit 1
  fi
done
cp starlane/config.html starlane/package.json starlane/thumbnail.png build/starlane/
du -ab build/starlane | sort -n | tail -20
