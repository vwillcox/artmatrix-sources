# Runs the real plugin on the board for about 30 seconds from this computer (over mpremote
# mount), printing the mean and worst frame time every 5 seconds and saving three raw
# screenshots to cap/out/play_0*.raw. The record of games and any error log go to cap/out
# on this computer: nothing is written to the board.
#
#   TIME=75 cap/run.sh plugin.py
#   uv run --with pillow python tools/sheet.py play_     (turns the .raw files into a sheet)
import time
import gc

SECONDS = 30
SHOTS = (9000, 17000, 25000)  # ms into the run

plugin = __import__("/remote/skyguard")
plugin.SAVE = "/remote/cap/out/games.json"  # the error log goes beside it
start = time.ticks_ms()
last_report = start
frames = 0
total = 0
worst = 0
shot = 0
bufs = []
while True:
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if plugin.game is None or plugin.art is None:
        print("load step %d took %d ms" % (plugin.loading, took))
        last_report = time.ticks_ms()
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    if shot < len(SHOTS) and elapsed > SHOTS[shot]:
        # kept in memory: writing over the mount now would stall the frame clock
        bufs.append(bytes(memoryview(screen)))
        shot += 1
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        g = plugin.game
        print("%5.1fs W%d %-6s %4.1f fps, mean %d ms, worst %d ms, foes %d, sparks %d" % (
            elapsed / 1000, g.wave, plugin.parts["game"].STATE_NAMES[g.state], frames / 5.0,
            total // max(1, frames), worst, len(g.foes), plugin.art.sparks[0]))
        frames = 0
        total = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
for i, b in enumerate(bufs):
    with open("/remote/cap/out/play_%02d.raw" % i, "wb") as fh:
        fh.write(b)
print("free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
