# Runs the real plugin on the board for a short while from this computer (over
# mpremote mount), timing frames and saving one screenshot to cap/out/play_00.raw.
# The record of games goes to cap/out on this computer: nothing is written to the board.
import time
import gc

SECONDS = 20

plugin = __import__("/remote/vortex")
plugin.SAVE = "/remote/cap/out/games.json"
start = time.ticks_ms()
last_report = start
frames = 0
total = 0
worst = 0
shot = False
while True:
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if plugin.game is None:
        print("load step %d took %d ms" % (plugin.loading, took))
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    if not shot and elapsed > 12000:
        with open("/remote/cap/out/play_00.raw", "wb") as fh:
            fh.write(memoryview(screen))
        shot = True
    if time.ticks_diff(time.ticks_ms(), last_report) > 4000:
        g = plugin.game
        print("%5.1fs L%d %-6s %4.1f fps, mean %d ms, worst %d ms, free %d kB" % (
            elapsed / 1000, g.level, plugin.parts["game"].STATE_NAMES[g.state], frames / 4.0,
            total // max(1, frames), worst, gc.mem_free() // 1024))
        frames = 0
        total = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
print("CAPTURE DONE")
