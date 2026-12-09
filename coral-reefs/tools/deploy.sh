#!/usr/bin/env bash
# Copies the plugin (about 290 kB, a minute or two) to the board over USB, into
# /lib/plugins/coral_reefs, a file at a time. Then ALWAYS resets the board and waits for its
# web page, so it is never left stopped. The firmware finds a new folder at boot and adds it
# switched off: switch it on from the board's settings page.
#
# Usage: tools/deploy.sh [board-address]   (default: 10.0.0.51)
#        FILES="scene.py package.json" tools/deploy.sh   copies just those
cd "$(dirname "$0")/../coral_reefs" || exit 1
BOARD="${1:-10.0.0.51}"
TARGET=":/lib/plugins/coral_reefs"

# what package.json lists is what an install from the catalogue would put there
ALL="package.json $(python3 -c 'import json; print(" ".join(src for _, src in json.load(open("package.json"))["urls"]))')"

timeout 30 uvx mpremote connect /dev/ttyACM0 fs mkdir "$TARGET" > /dev/null 2>&1
for file in ${FILES:-$ALL}; do
  if timeout 120 uvx mpremote connect /dev/ttyACM0 fs cp "$file" "$TARGET/$file" > /dev/null 2>&1; then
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
