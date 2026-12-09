#!/usr/bin/env bash
# Takes screenshots of the plugin from the board, safely: it runs from this computer
# over USB, nothing is written to the board's storage, and the pictures are saved in
# cap/out. Whatever happens, the board is then reset and this waits for its web page,
# so it is never left stopped.
#
#   cap/run.sh [run names...]     every run in cap/plan.json, or just those named
cd "$(dirname "$0")/.."
python3 - "$@" <<'PY'
import json, sys
plan = json.load(open("cap/plan.json"))
plan["only"] = sys.argv[1:] or None
json.dump(plan, open("cap/plan.json", "w"), indent=1)
PY

timeout ${TIME:-240} uvx mpremote connect /dev/ttyACM0 mount . exec "exec(open('/remote/cap/cap.py').read())" 2>&1 | grep -v "^Local directory" | tail -60
echo "capture exit: ${PIPESTATUS[0]}"

timeout 30 uvx mpremote connect /dev/ttyACM0 reset > /dev/null 2>&1
echo "reset exit: $?"

if curl -s -o /dev/null --max-time 3 --retry 15 --retry-delay 2 --retry-all-errors http://10.0.0.51/plugins.json; then
  echo "board healthy: web page is up"
else
  echo "BOARD DID NOT COME BACK"
  exit 1
fi
cd cap/out && ls *.raw >/dev/null 2>&1 && uvx --with pillow python ../../tools/raw2png.py *.raw > /dev/null && rm -f *.raw && echo "pngs in cap/out"
