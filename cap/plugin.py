# Runs Rock Clock on the board for 70 seconds from this computer (over mpremote mount), so
# a minute always turns. Times frames, and saves screenshots to cap/out as the ship lines
# up (rc_00), just after the digit breaks (rc_01) and once the new time is whole (rc_02).
# Nothing is written to the board: its error log is sent here too.
import sys
import time
import gc

sys.path.append("/")  # the firmware's config module, which timezones reads (nothing is printed from it)

SECONDS = 70

plugin = __import__("/remote/rock_clock")
plugin.error_log = lambda: "/remote/cap/out/errors.txt"
start = time.ticks_ms()
last_report = start
frames = 0
total = 0
worst = 0
saved = 0


def save(n):
    with open("/remote/cap/out/rc_%02d.raw" % n, "wb") as fh:
        fh.write(memoryview(screen))


while True:
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    w = plugin.world
    if w is None:
        print("load step %d took %d ms" % (plugin.loading, took))
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    ev = w.event
    if saved == 0 and ev is not None and not ev.done and ev.left < 0.6:
        save(0)
        saved = 1
    elif saved == 1 and ev is not None and ev.done and ev.after > 0.35:
        save(1)
        saved = 2
    elif saved == 2 and ev is None:
        save(2)
        saved = 3
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        f = plugin.face
        print("%5.1fs %s mean %d ms, worst %d ms, rocks %d, pieces %d, sparks %d, free %d kB" % (
            elapsed / 1000, f.text(), total // max(1, frames), worst, len(w.rocks),
            sum(len(x) for x in f.loose) + len(f.dust), plugin.art.sparks[0], gc.mem_free() // 1024))
        frames = 0
        total = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
print("deaths %d, jumps %d, missed minutes %d" % (w.deaths, w.jumps, w.forced))
print("CAPTURE DONE")
