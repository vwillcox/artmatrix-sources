#!/usr/bin/env bash
# Builds build/foundry: every module compiled to .mpy for the board's Cortex-M33 (quick to
# import, and vec.py's viper code becomes machine code), plus __init__.py, the level and
# picture data, the settings page, package.json and the thumbnail. Runs on this computer only.
cd "$(dirname "$0")/.." || exit 1
uv run -q python3 tools/package.py || exit 1
rm -rf build/foundry
mkdir -p build/foundry/data
for src in foundry/*.py; do
  name=$(basename "$src" .py)
  if [ "$name" = "__init__" ]; then
    cp "$src" build/foundry/
  else
    uvx --from mpy-cross==1.29.0.post2 mpy-cross -march=armv7emsp -o "build/foundry/$name.mpy" "$src" || exit 1
  fi
done
cp foundry/data/*.bin build/foundry/data/
cp foundry/config.html foundry/package.json foundry/thumbnail.png build/foundry/
ls -l build/foundry build/foundry/data
echo "files: $(find build/foundry -type f | wc -l)"
du -sb build/foundry
