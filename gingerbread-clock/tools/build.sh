#!/usr/bin/env bash
# Builds build/gingerbread_clock, what goes on the board: the plugin and cheer.py (the
# CheerLights helper) compiled to .mpy for the board's Cortex-M33 (quick to import, small
# on flash), its art, settings page, package.json and thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/gingerbread_clock
mkdir -p build/gingerbread_clock
for name in __init__ cheer; do
  uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/gingerbread_clock/$name.mpy" "gingerbread_clock/$name.py" || exit 1
done
for f in art.bin config.html package.json thumbnail.png; do
  [ -f "gingerbread_clock/$f" ] && cp "gingerbread_clock/$f" build/gingerbread_clock/
done
ls -l build/gingerbread_clock
# flash is counted in 4 kB blocks, one more for the folder
python3 - <<'PY'
import os
d = "build/gingerbread_clock"
blocks = 1 + sum(-(-os.path.getsize(os.path.join(d, f)) // 4096) for f in os.listdir(d))
print("on flash: %d blocks, %d kB" % (blocks, blocks * 4))
PY
