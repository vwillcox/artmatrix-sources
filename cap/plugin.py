# Runs Last Light on the board for about 30 seconds from this computer (over mpremote
# mount), timing frames, and saves three screenshots to cap/out (ll_00..02.raw). It
# starts at wave WAVE so the sky is busy. The record of games and the error log go to
# cap/out on this computer: nothing is written to the board.
import time
import gc

SECONDS = 30
WAVE = 12

plugin = __import__("/remote/last_light")
plugin.SAVE = "/remote/cap/out/games.json"
plugin.error_log = lambda: "/remote/cap/out/errors.txt"
start = time.ticks_ms()
last_report = start
frames = 0
total = 0
worst = 0
saved = 0
jumped = False
while True:
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    g = plugin.game
    if g is None:
        print("load step %d took %d ms" % (plugin.loading, took))
        continue
    if not jumped:
        g.wave = WAVE - 1
        g.next_wave(first=True)
        jumped = True
        print("first frame (build) took %d ms" % took)
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    if saved < 3 and elapsed > 8000 + saved * 7000:
        with open("/remote/cap/out/ll_%02d.raw" % saved, "wb") as fh:
            fh.write(memoryview(screen))
        saved += 1
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        print("%5.1fs wave %d %-5s threats %2d rings %2d: mean %d ms, worst %d ms" % (
            elapsed / 1000, g.wave, plugin.parts["game"].STATE_NAMES[g.state], len(g.threats),
            len(g.blooms), total // max(1, frames), worst))
        frames = 0
        total = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
print("free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
