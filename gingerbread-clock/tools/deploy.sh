#!/usr/bin/env bash
# Copies build/gingerbread_clock (made by tools/build.sh) to the board over USB, into
# /lib/plugins/gingerbread_clock, one file at a time, each with its own time limit, holding
# the shared board lock. Then ALWAYS resets the board and waits for its web page, so it is
# never left stopped. The firmware adds a new plugin folder switched off.
#
# Usage: tools/deploy.sh [board-address]   (default: 10.0.0.51)
#        FILES="__init__.mpy" tools/deploy.sh   copies just those
cd "$(dirname "$0")/../build/gingerbread_clock" || exit 1
BOARD="${1:-10.0.0.51}"
TARGET=":/lib/plugins/gingerbread_clock"
exec 9>/tmp/claude-1000/s/588321115999/scratchpad/board.lock
flock 9

timeout 30 uvx mpremote connect /dev/ttyACM0 fs mkdir "$TARGET" > /dev/null 2>&1
for file in ${FILES:-$(ls)}; do
  if timeout 60 uvx mpremote connect /dev/ttyACM0 fs cp "$file" "$TARGET/$file" > /dev/null 2>&1; then
    echo "copied $file"
  else
    echo "FAILED to copy $file"
  fi
done

timeout 30 uvx mpremote connect /dev/ttyACM0 reset > /dev/null 2>&1
echo "reset exit: $?"

if curl -s -o /dev/null --max-time 3 --retry 15 --retry-delay 2 --retry-all-errors "http://$BOARD/plugins.json"; then
  echo "board healthy: web page is up"
else
  echo "BOARD DID NOT COME BACK"
  exit 1
fi
