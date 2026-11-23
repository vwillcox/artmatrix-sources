#!/usr/bin/env bash
# Copies build/foundry/data (the levels, textures, sprites and tool picture) to the board,
# into /lib/plugins/foundry/data, one file at a time, each with its own time limit. Then
# ALWAYS resets the board and waits for its web page. tools/deploy.sh copies only the
# plain files, so run this after it.
cd "$(dirname "$0")/../build/foundry/data" || exit 1
TARGET=":/lib/plugins/foundry/data"

timeout 30 uvx mpremote connect /dev/ttyACM0 fs mkdir "$TARGET" > /dev/null 2>&1
for file in ${FILES:-$(ls)}; do
  if timeout 90 uvx mpremote connect /dev/ttyACM0 fs cp "$file" "$TARGET/$file" > /dev/null 2>&1; then
    echo "copied data/$file"
  else
    echo "FAILED to copy data/$file"
  fi
done

timeout 30 uvx mpremote connect /dev/ttyACM0 reset > /dev/null 2>&1
echo "reset exit: $?"

if curl -s -o /dev/null --max-time 3 --retry 15 --retry-delay 2 --retry-all-errors "http://10.0.0.51/plugins.json"; then
  echo "board healthy: web page is up"
else
  echo "BOARD DID NOT COME BACK"
  exit 1
fi
