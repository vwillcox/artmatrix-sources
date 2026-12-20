#!/usr/bin/env bash
# Copies build/advent_calendar (made by tools/build.sh) to the board over USB, into
# /lib/plugins/advent_calendar, one file at a time, each with its own time limit, holding the
# shared board lock. Then ALWAYS resets the board and waits for its web page, so it is never
# left stopped. The firmware adds a new plugin folder switched off. The pictures and films
# go on the SD card instead: tools/sd-copy.sh.
#
# Usage: tools/deploy.sh                 everything in build/advent_calendar
#        FILES="kern.mpy" tools/deploy.sh just those
cd "$(dirname "$0")/../build/advent_calendar" || exit 1
TARGET=":/lib/plugins/advent_calendar"
LOCK=/tmp/claude-1000/s/588321115999/scratchpad/board.lock
exec 9>"$LOCK"
flock 9

timeout 30 uvx mpremote connect /dev/ttyACM0 fs mkdir "$TARGET" > /dev/null 2>&1
for file in ${FILES:-$(ls)}; do
  if timeout 90 uvx mpremote connect /dev/ttyACM0 fs cp "$file" "$TARGET/$file" > /dev/null 2>&1; then
    echo "copied $file"
  else
    echo "FAILED to copy $file"
  fi
done

timeout 30 uvx mpremote connect /dev/ttyACM0 reset > /dev/null 2>&1
echo "reset exit: $?"
if curl -s -o /dev/null --max-time 3 --retry 15 --retry-delay 2 --retry-all-errors http://10.0.0.51/plugins.json; then
  echo "board healthy: web page is up"
else
  echo "BOARD DID NOT COME BACK"
  exit 1
fi
