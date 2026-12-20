#!/usr/bin/env bash
# Runs a capture script on the board from this computer, safely, holding the shared board
# lock.
#
#   cap/run.sh [script.py]     (default plugin.py)
#
# The plugin runs over USB from this folder (build/gingerbread_clock, the .mpy the board
# would run): nothing is written to the board's storage, and pictures are saved here in
# cap/out. Whatever happens, the board is then reset, and this waits for its web page to
# answer, so it is never left stopped.
cd "$(dirname "$0")/.." || exit 1
mkdir -p cap/out
exec 9>/tmp/claude-1000/s/588321115999/scratchpad/board.lock
flock 9

timeout ${TIME:-120} uvx mpremote connect /dev/ttyACM0 mount . exec "exec(open('/remote/cap/${1:-plugin.py}').read())" 2>&1 | grep -v "^Local directory" | tail -40
echo "capture exit: ${PIPESTATUS[0]}"

timeout 30 uvx mpremote connect /dev/ttyACM0 reset > /dev/null 2>&1
echo "reset exit: $?"

if curl -s -o /dev/null --max-time 3 --retry 15 --retry-delay 2 --retry-all-errors http://10.0.0.51/plugins.json; then
  echo "board healthy: web page is up"
else
  echo "BOARD DID NOT COME BACK"
  exit 1
fi
