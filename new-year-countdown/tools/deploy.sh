#!/usr/bin/env bash
# Copies the plugin as built into artmatrix-my-plugins (repo-tools/build_repo.py) to the board over USB, into
# /lib/plugins/new_year_countdown, one file at a time, each with its own time limit. Then ALWAYS
# resets the board and waits for its web page, so it is never left stopped. The
# firmware adds a new plugin folder switched off.
#
# Usage: tools/deploy.sh [board-address]   (default: 10.0.0.51)
#        FILES="game.mpy" tools/deploy.sh   copies just those
#        REPLACE=1 FILES=... tools/deploy.sh deletes each first (the board's storage is full)
cd "$HOME/Projects/artmatrix-my-plugins/new_year_countdown" || exit 1
BOARD="${1:-10.0.0.51}"
TARGET=":/lib/plugins/new_year_countdown"

timeout 30 uvx mpremote connect /dev/ttyACM0 fs mkdir "$TARGET" > /dev/null 2>&1
for file in ${FILES:-$(ls)}; do
  # REPLACE=1: delete the board's copy first, so a full disk has room for the new one
  [ -n "$REPLACE" ] && timeout 30 uvx mpremote connect /dev/ttyACM0 fs rm "$TARGET/$file" > /dev/null 2>&1
  if timeout 90 uvx mpremote connect /dev/ttyACM0 fs cp "$file" "$TARGET/$file" > /dev/null 2>&1; then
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
