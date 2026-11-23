# Looks for slow frames in the installed copy (/lib/plugins/seaside) following the real day:
# 70 s of update(), covering two of the 30 s light updates, and a line for every frame over
# 25 ms: when it came, how long it took, and whether a relight (rgen) or the next scene (gen)
# was being built then. Nothing is written to the board. Start it with:
#   TIME=110 cap/run.sh hitch.py
import gc
import os
import time

os.chdir("/")  # as the firmware runs it, not from the mounted folder
plugin = __import__("/lib/plugins/seaside")
plugin.cfg["sun"] = "local"  # in memory only
start = time.ticks_ms()
slow = []
frames = total = 0
while time.ticks_diff(time.ticks_ms(), start) < 70000:
    relight = getattr(plugin, "rgen", None) is not None
    building = getattr(plugin, "gen", None) is not None
    t0 = time.ticks_us()
    plugin.update()
    took = time.ticks_diff(time.ticks_us(), t0)
    if plugin.cur is None or plugin.fade or getattr(plugin, "dark", False):
        continue
    frames += 1
    total += took
    if took > 25000 and len(slow) < 40:
        slow.append((time.ticks_diff(time.ticks_ms(), start), took, relight, building))
print("%d frames, mean %.1f ms, %d over 25 ms" % (frames, total / 1000 / max(frames, 1), len(slow)))
for at, took, relight, building in slow:
    print("  at %5.1f s: %5.1f ms%s%s" % (at / 1000, took / 1000, "  relighting" if relight else "",
                                         "  building next scene" if building else ""))
gc.collect()
w = plugin.where
print("place: %s" % ("%.1f, %.1f" % w if w else "not found"))
print("free %d kB, crashes %d" % (gc.mem_free() // 1024, len(plugin.crashes)))
print("CAPTURE DONE")
