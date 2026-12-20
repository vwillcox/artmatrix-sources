#!/usr/bin/env bash
# Runs a capture or probe script on the board from this computer, safely.
#
#   cap/run.sh [script.py]     (default plugin.py; TIME=seconds sets the time limit, default 90)
#   DAY=7 cap/run.sh plugin.py one visit with the date pretended to be 7 December, 09:00
#
# The plugin runs over USB from this folder (mpremote mount): nothing is written to the
# board's storage, and pictures are saved here in cap/out. It holds the shared board lock,
# so other agents take turns. Whatever happens, the board is then reset, and this waits for
# its web page to answer, so it is never left stopped.
cd "$(dirname "$0")/.." || exit 1
mkdir -p cap/out
LOCK=/tmp/claude-1000/s/588321115999/scratchpad/board.lock
exec 9>"$LOCK"
flock 9

timeout ${TIME:-90} uvx mpremote connect /dev/ttyACM0 mount -l . exec "DAY=${DAY:-0}; CHEER=${CHEER:-0}; exec(open('/remote/cap/${1:-plugin.py}').read())" 2>&1 | grep -v "^Local directory" | tail -${LINES_SHOWN:-40}
echo "capture exit: ${PIPESTATUS[0]}"

timeout 30 uvx mpremote connect /dev/ttyACM0 reset > /dev/null 2>&1
echo "reset exit: $?"

if curl -s -o /dev/null --max-time 3 --retry 15 --retry-delay 2 --retry-all-errors http://10.0.0.51/plugins.json; then
  echo "board healthy: web page is up"
else
  echo "BOARD DID NOT COME BACK"
  exit 1
fi
