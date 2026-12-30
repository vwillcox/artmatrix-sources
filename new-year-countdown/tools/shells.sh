#!/usr/bin/env bash
# Renders every kind of shell in Blender, six at a time on two threads each, into art3d/ (not
# in git), then packs them into new_year_countdown/shells.bin. art3d/sheet.png shows them.
cd "$(dirname "$0")/.." || exit 1
mkdir -p art3d
printf '%s\n' ${*:-peony chrysanthemum willow palm saturn crossette strobe} |
  xargs -P 6 -I{} sh -c 'blender -b --factory-startup -P tools/shells3d.py -- {} art3d > art3d/{}.log 2>&1; grep -E "^SHELL|Error" art3d/{}.log || echo "{} FAILED"'
uv run -q --with numpy --with pillow python tools/pack_shells.py art3d art3d/sheet.png
