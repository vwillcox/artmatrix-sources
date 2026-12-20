#!/usr/bin/env bash
# Copies files to the board's SD card, into /sd/advent_calendar, over USB: one file a
# command, each with its own time limit (mpremote writes ~14 kB a second, so a 200 kB film
# takes ~15 s). Holds the shared board lock. Then ALWAYS resets the board and waits for its
# web page, so it is never left stopped.
#
#   tools/sd-copy.sh sd/advent_calendar/day07.clip sd/advent_calendar/day07.thm
#   tools/sd-copy.sh sd/advent_calendar/*          everything (calendar.jpg, all films)
cd "$(dirname "$0")/.." || exit 1
mkdir -p build
LOCK=/tmp/claude-1000/s/588321115999/scratchpad/board.lock
exec 9>"$LOCK"
flock 9
for file in "$@"; do
  name=$(basename "$file")
  if timeout 180 uvx mpremote connect /dev/ttyACM0 run tools/sdmount.py fs cp "$file" ":/sd/advent_calendar/$name" > build/sdcopy.log 2>&1; then
    echo "copied $name ($(stat -c %s "$file") bytes)"
  else
    echo "FAILED to copy $name:"; tail -3 build/sdcopy.log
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
