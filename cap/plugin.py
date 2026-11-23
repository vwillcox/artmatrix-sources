# Runs the real plugin on the board for about 30 s from this computer (over mpremote
# mount), timing frames and saving three screenshots to cap/out/play_0N.raw. The record of
# games goes to cap/out on this computer: nothing is written to the board.
#
#   cap/run.sh plugin.py      then    uv run --with pillow python tools/sheet.py play_
import time
import gc

SECONDS = 30
SHOTS = (10000, 18000, 26000)

plugin = __import__("/remote/foundry")
plugin.SAVE = "/remote/cap/out/games.json"
start = time.ticks_ms()
last_report = start
frames = 0
total = 0
worst = 0
shots = 0
while True:
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if plugin.game is None or plugin.view is None or plugin.view.meshes is None:
        print("load step took %d ms" % took)
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    if shots < len(SHOTS) and elapsed > SHOTS[shots]:
        with open("/remote/cap/out/play_%02d.raw" % shots, "wb") as fh:
            fh.write(memoryview(screen))
        shots += 1
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        g = plugin.game
        v = plugin.view
        print("%5.1fs S%d %-7s %4.1f fps, mean %d ms, worst %d ms, cells %d, cards %d, free %d kB" % (
            elapsed / 1000, g.stage + 1, plugin.parts["game"].STATE_NAMES[g.state], frames / 5.0,
            total // max(1, frames), worst, getattr(v, "drawn", -1), getattr(v, "cards_used", -1), gc.mem_free() // 1024))
        frames = 0
        total = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
print("CAPTURE DONE")
