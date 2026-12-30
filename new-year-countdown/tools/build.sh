#!/usr/bin/env bash
# Builds build/new_year_countdown, what goes on the board: every module compiled to .mpy for the board's Cortex-M33 (quick to import, small
# on flash), its art, settings page, package.json and thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/new_year_countdown
mkdir -p build/new_year_countdown
for name in __init__ cheer feed font kern; do
  uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/new_year_countdown/$name.mpy" "new_year_countdown/$name.py" || exit 1
done
for f in art.bin cities.bin shells.bin config.html package.json thumbnail.png; do
  [ -f "new_year_countdown/$f" ] && cp "new_year_countdown/$f" build/new_year_countdown/
done
ls -l build/new_year_countdown
# flash is counted in 4 kB blocks, one more for the folder
python3 - <<'PY'
import os
d = "build/new_year_countdown"
blocks = 1 + sum(-(-os.path.getsize(os.path.join(d, f)) // 4096) for f in os.listdir(d))
print("on flash: %d blocks, %d kB" % (blocks, blocks * 4))
PY
