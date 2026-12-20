#!/usr/bin/env bash
# Puts the sound bank on the Tiny FX over its own USB (quicker than the Art Matrix copying
# it from the SD card), with its index, so the SD card copy only has what is left to do.
#
#   tools/tfx_seed.sh                    every sound in bank/
#   HOLD="s_gull4 r_fish3" tools/tfx_seed.sh   all but these (to test the SD card copy)
#
# Also takes away the two test sounds and Pimoroni's example programs (backed up in
# ~/tinyfx-backup), then restarts the Tiny FX.
cd "$(dirname "$0")/.." || exit 1
set -e
mkdir -p build
: > build/tfx_index.txt
files=()
while read -r name size crc; do
  [ -z "$name" ] && continue
  case " $HOLD " in *" $name "*) echo "holding back $name"; continue ;; esac
  files+=("bank/$name.wav")
  echo "$name $size $crc" >> build/tfx_index.txt
done < bank/index.txt
echo 0 > build/tfx_bank.txt
echo "copying ${#files[@]} sounds"
TIME=60 tools/tfx.sh exec "
import os
for f in ('t_noise', 't_beep'):
    try: os.remove('/sounds/' + f + '.wav')
    except OSError: pass
def rmtree(d):
    for name, kind, *_ in os.ilistdir(d):
        p = d + '/' + name
        rmtree(p) if kind == 0x4000 else os.remove(p)
    os.rmdir(d)
try: rmtree('/examples')
except OSError: pass
print('free kB', os.statvfs('/')[0] * os.statvfs('/')[3] // 1024)
"
TIME=600 tools/tfx.sh fs cp "${files[@]}" :sounds/ + fs cp build/tfx_index.txt :sounds/index.txt + fs cp build/tfx_bank.txt :sounds/bank.txt > build/tfx_seed.log 2>&1
tail -3 build/tfx_seed.log
TIME=60 tools/tfx.sh exec "import os; print(len(os.listdir('/sounds')), 'files in /sounds; free kB', os.statvfs('/')[0] * os.statvfs('/')[3] // 1024)"
TIME=30 tools/tfx.sh reset
