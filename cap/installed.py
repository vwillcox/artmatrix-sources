# Checks the installed copy (/lib/plugins/seaside, with the .mpy files) imports and runs on
# the board: 15 s of update(), frame times, and one screenshot to cap/out/installed.raw.
# Nothing is written to the board. Start it with: cap/run.sh installed.py
import time

plugin = __import__("/lib/plugins/seaside")
start = time.ticks_ms()
frames = total = worst = 0
shot = False
while time.ticks_diff(time.ticks_ms(), start) < 15000:
    t0 = time.ticks_us()
    plugin.update()
    took = time.ticks_diff(time.ticks_us(), t0)
    if plugin.cur is None:
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    if not shot and time.ticks_diff(time.ticks_ms(), start) > 10000:
        with open("/remote/cap/out/installed.raw", "wb") as fh:
            fh.write(memoryview(screen))
        shot = True
print("installed copy: %d frames, mean %.1f ms, worst %.1f ms" % (frames, total / 1000 / max(frames, 1), worst / 1000))
print("CAPTURE DONE")
