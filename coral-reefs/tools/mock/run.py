"""Runs the plugin on this computer and saves frames.

    uv run --with pillow --with numpy python tools/mock/run.py OUT_DIR SETTINGS_JSON SECONDS [SECONDS ...]

Steps the plugin at 30 frames a second on a fake clock and saves the screen at
each time given (seconds since start) as OUT_DIR/t<secs>.png.
"""

import json
import os
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(__file__))
import board  # noqa: E402

HERE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
out_dir = sys.argv[1]
board.SETTINGS.update(json.loads(sys.argv[2]))
times = sorted(float(t) for t in sys.argv[3:])
os.makedirs(out_dir, exist_ok=True)

# the plugin goes in a folder named the way the board names it
root = "/tmp/claude-1000/coral-mock/lib/plugins"
os.makedirs(root, exist_ok=True)
target = os.path.join(root, "coral_reefs")
if os.path.lexists(target):
    os.remove(target) if os.path.islink(target) else shutil.rmtree(target)
os.symlink(os.path.join(HERE, "coral_reefs"), target)

start = time.time()
plugin = __import__(target)
print("import", round(time.time() - start, 2), "s (host)")
frame = 0
spent = 0.0
for t in times:
    while board.clock["ms"] < t * 1000:
        board.clock["ms"] += 33
        a = time.time()
        plugin.update()
        spent += time.time() - a
        frame += 1
    board.save(os.path.join(out_dir, f"t{t:06.1f}.png"))
print(frame, "frames,", round(spent / max(frame, 1) * 1000, 1), "ms each (host)")
print("reef", plugin.current, "readings", len(plugin.noaa.readings))
