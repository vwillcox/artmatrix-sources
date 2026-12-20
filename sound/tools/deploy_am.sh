#!/usr/bin/env bash
# Installs onto the Art Matrix over USB, a file a command, each with its own time limit.
# Then ALWAYS resets the board and waits for its web page, so it is never left stopped.
#
#   tools/deploy_am.sh sounds          the sound bank (bank/) to /sd/sounds on the SD card
#   ONLY="t_reef.wav index.txt" tools/deploy_am.sh sounds   just those files
#   tools/deploy_am.sh seaside         ~/Projects/artmatrix-sources/seaside/build/seaside
#   tools/deploy_am.sh weather_scenes  .../weather-scenes/build/weather_scenes
#   tools/deploy_am.sh coral_reefs     .../coral-reefs/coral_reefs (plain .py, as before)
#   tools/deploy_am.sh luminous_tide   .../luminous-tide/build/luminous_tide
#
# A plugin keeps its config.json and errors.txt. Where a .mpy goes on, a .py of the same
# name on the board is taken away (MicroPython would load the .py first). Nothing is
# switched on or off: the firmware keeps each plugin's on/off state.
cd "$(dirname "$0")/.." || exit 1
SRC=~/Projects/artmatrix-sources
AM=/dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_e0702be1aec06212-if00
mkdir -p build
case "$1" in
  sounds) FROM=bank; TARGET=:/sd/sounds; FILES=${ONLY:-$(cd bank && ls *.wav index.txt CREDITS.txt)} ;;
  seaside) FROM=$SRC/seaside/build/seaside ;;
  weather_scenes) FROM=$SRC/weather-scenes/build/weather_scenes ;;
  luminous_tide) FROM=$SRC/luminous-tide/build/luminous_tide ;;
  coral_reefs) FROM=$SRC/coral-reefs/coral_reefs
               FILES="package.json $(python3 -c 'import json; print(" ".join(s for _, s in json.load(open("'"$FROM"'/package.json"))["urls"]))')" ;;
  *) echo "what to install? sounds, seaside, weather_scenes, coral_reefs or luminous_tide"; exit 1 ;;
esac
TARGET=${TARGET:-:/lib/plugins/$1}
FILES=${FILES:-$(cd "$FROM" && ls)}

if [ "$1" = sounds ]; then
  PRE="run tools/sdmount.py"  # an mpremote session's soft reset unmounts the card
else
  PRE=""
  timeout 60 uvx mpremote connect "$AM" fs mkdir "$TARGET" > /dev/null 2>&1  # a new plugin
  timeout 60 uvx mpremote connect "$AM" fs ls "$TARGET" > build/deploy_ls.txt 2>&1
  echo "on the board before:"; sed 's/^/  /' build/deploy_ls.txt | head -30
fi

for f in $FILES; do
  if timeout 180 uvx mpremote connect "$AM" $PRE fs cp "$FROM/$f" "$TARGET/$f" > build/deploy.log 2>&1; then
    echo "copied $f ($(stat -c %s "$FROM/$f") bytes)"
  else
    echo "FAILED to copy $f:"; tail -3 build/deploy.log
  fi
  case "$f" in
    *.mpy) py="${f%.mpy}.py"
           if grep -q " $py$" build/deploy_ls.txt 2>/dev/null; then
             timeout 60 uvx mpremote connect "$AM" fs rm "$TARGET/$py" > /dev/null 2>&1 && echo "  took away the old $py"
           fi ;;
  esac
done

timeout 30 uvx mpremote connect "$AM" reset > /dev/null 2>&1
echo "reset exit: $?"
if curl -s -o /dev/null --max-time 3 --retry 15 --retry-delay 2 --retry-all-errors http://10.0.0.51/plugins.json; then
  echo "board healthy: web page is up"
else
  echo "BOARD DID NOT COME BACK"
  exit 1
fi
