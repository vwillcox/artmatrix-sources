# Times Vortex on a busy late level on the board: starts at level 20 with the expert pilot,
# runs for 20 seconds from this computer (over mpremote mount) and saves one screenshot
# to cap/out/busy_00.raw. Nothing is written to the board.
import time
import gc

SECONDS = 20
LEVEL = 20

plugin = __import__("/remote/vortex")
plugin.SAVE = "/remote/cap/out/games.json"
plugin.skill = "expert"
start = time.ticks_ms()
last_report = start
frames = 0
total = 0
worst = 0
shot = False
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
        g.start_level(LEVEL)
        jumped = True
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    if not shot and elapsed > 14000:
        with open("/remote/cap/out/busy_00.raw", "wb") as fh:
            fh.write(memoryview(screen))
        shot = True
    if time.ticks_diff(time.ticks_ms(), last_report) > 4000:
        print("%5.1fs L%d %-6s mean %d ms, worst %d ms, things %d, sparks %d, free %d kB" % (
            elapsed / 1000, g.level, plugin.parts["game"].STATE_NAMES[g.state], total // max(1, frames), worst,
            len(g.things), plugin.art.sparks[0], gc.mem_free() // 1024))
        frames = 0
        total = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
print("CAPTURE DONE")
