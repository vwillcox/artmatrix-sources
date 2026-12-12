#!/usr/bin/env bash
# Builds build/cheerlights: every module except __init__.py compiled to .mpy for the board's
# Cortex-M33 (quick to import, and the viper kernels become machine code), plus __init__.py,
# the backdrops, the settings page, package.json and the thumbnail. Runs on this computer only.
#
#   tools/build.sh             everything, from scratch
#   tools/build.sh wheel ...   just those scenes (with their <scene>art module and .bin files)
#                              and the files every install needs, into the build already there
cd "$(dirname "$0")/.." || exit 1
compile() {
  uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/cheerlights/$1.mpy" "cheerlights/$1.py" || exit 1
}
if [ $# -eq 0 ]; then
  rm -rf build/cheerlights
  mkdir -p build/cheerlights
  for src in cheerlights/*.py; do
    name=$(basename "$src" .py)
    [ "$name" = "__init__" ] && continue
    compile "$name"
  done
  cp cheerlights/*.bin build/cheerlights/
else
  mkdir -p build/cheerlights
  for name in "$@"; do
    compile "$name"
    [ -f "cheerlights/${name}art.py" ] && compile "${name}art"
    cp cheerlights/"$name".bin build/cheerlights/ 2>/dev/null
    cp cheerlights/"$name"_data.bin build/cheerlights/ 2>/dev/null
  done
fi
python3 tools/pack.py build/cheerlights || exit 1
cp cheerlights/__init__.py cheerlights/config.html cheerlights/package.json cheerlights/thumbnail.png build/cheerlights/
ls -l build/cheerlights | tail -n +2 | wc -l
du -sb build/cheerlights
