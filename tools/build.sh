#!/usr/bin/env bash
# Builds build/stack_clock: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and vec.py's viper code becomes machine code), plus __init__.py, the settings
# page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/stack_clock
mkdir -p build/stack_clock
for src in stack_clock/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/stack_clock/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/stack_clock/$name.mpy" "$src" || exit 1
  fi
done
cp stack_clock/config.html stack_clock/package.json stack_clock/thumbnail.png build/stack_clock/
ls -l build/stack_clock
du -sb build/stack_clock
