#!/bin/bash
# Run mpremote against the Tiny FX W only, picked by its USB serial number so a
# command can never reach the Art Matrix (which is the other MicroPython board).
#   tools/tfx.sh exec "print(1)"      tools/tfx.sh fs ls :/      tools/tfx.sh reset
TFX=/dev/serial/by-id/usb-MicroPython_Board_in_FS_mode_de638c30d7336432-if00
if [ ! -e "$TFX" ]; then
    echo "Tiny FX not on USB ($TFX missing)" >&2
    exit 1
fi
exec timeout "${TIME:-120}" uvx mpremote connect "$TFX" "$@"
