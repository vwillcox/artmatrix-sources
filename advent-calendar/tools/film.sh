#!/usr/bin/env bash
# Renders one day's film (or the calendar picture) in Blender and packs it for the card.
#
#   tools/film.sh 7              renders tools/films/day07.py -> sd/advent_calendar/day07.clip + .thm
#   tools/film.sh 7 --frames 0,20,40   just those frames, to try a look quickly (not packed)
#   tools/film.sh calendar       renders tools/films/calendar.py -> sd/advent_calendar/calendar.jpg
#
# Frames go in build/dayNN/ (delete them afterwards if you like). Needs Blender 5 and uv.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
PACK=(uv run -q --with pillow --with numpy tools/pack.py)

if [ "$1" = calendar ]; then
  rm -rf build/calendar
  blender -b -P tools/render.py -- calendar build/calendar --size 512 | grep -E "frames$|Error|Traceback" || true
  "${PACK[@]}" picture build/calendar/000.png
  exit 0
fi

DAY=$(printf "%02d" "$((10#$1))")
shift
rm -rf "build/day$DAY"
blender -b -P tools/render.py -- "day$DAY" "build/day$DAY" "$@" | grep -E "frames$|Error|Traceback|line [0-9]" || true
if [ $# -gt 0 ]; then
  echo "test frames in build/day$DAY (not packed)"
  exit 0
fi
"${PACK[@]}" film "$((10#$DAY))" "build/day$DAY"
