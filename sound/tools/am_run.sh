#!/usr/bin/env bash
# Runs a script on the Art Matrix from this computer, safely.
#
#   tools/am_run.sh tools/am_link.py
#
# The script is sent over and run from RAM (MODE=mount mounts the sound folder at
# /remote instead), so nothing is written to the board's storage. Whatever happens, the board is then reset, and this waits for its
# web page to answer, so it is never left stopped. The Art Matrix is picked by its USB
# serial number, so this can never reach the Tiny FX.
cd "$(dirname "$0")/.."
AM=/dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_e0702be1aec06212-if00

if [ "$MODE" = mount ]; then
  timeout ${TIME:-60} uvx mpremote connect "$AM" mount . exec "import os; os.chdir('/'); exec(open('/remote/$1').read())" 2>&1 | grep -v "^Local directory" | tail -${LINES_OUT:-40}
else
  # the script's text is sent and run from RAM: no mount, nothing written
  timeout ${TIME:-60} uvx mpremote connect "$AM" run "$1" 2>&1 | tail -${LINES_OUT:-40}
fi
echo "run exit: ${PIPESTATUS[0]}"

timeout 30 uvx mpremote connect "$AM" reset > /dev/null 2>&1
echo "reset exit: $?"

if curl -s -o /dev/null --max-time 3 --retry 15 --retry-delay 2 --retry-all-errors http://10.0.0.51/plugins.json; then
  echo "board healthy: web page is up"
else
  echo "BOARD DID NOT COME BACK"
  exit 1
fi
