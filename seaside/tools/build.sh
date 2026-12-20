#!/usr/bin/env bash
# Builds build/seaside: kern.py, scene.py and sun.py compiled to .mpy for the board's
# Cortex-M33 (quick to import, and the viper kernels become machine code), plus __init__.py,
# the textures, the settings page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
rm -rf build/seaside
mkdir -p build/seaside
for name in kern scene sun artsound; do
  uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/seaside/$name.mpy" "seaside/$name.py" || exit 1
done
cp seaside/__init__.py seaside/tex.bin seaside/config.html seaside/package.json seaside/thumbnail.png build/seaside/
ls -l build/seaside
du -sb build/seaside
