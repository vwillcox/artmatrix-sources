# Runs the real Ridgeline plugin on the board for about 30 seconds from this computer
# (over mpremote mount), timing frames and saving three screenshots to cap/out/play_*.raw.
# The record of games and any error log go to cap/out on this computer: nothing is
# written to the board.
#
#   TIME=75 cap/run.sh plugin.py      then: uv run --with pillow python tools/sheet.py play_
import time
import gc

SECONDS = 30
SHOTS = (9000, 17000, 25000)  # ms after the game starts

plugin = __import__("/remote/ridgeline")
plugin.SAVE = "/remote/cap/out/games.json"  # errors.txt goes beside it
start = None
last_report = None
frames = 0
total = 0
worst = 0
all_frames = 0
all_total = 0
all_worst = 0
shot = 0
while True:
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    if plugin.game is None:
        print("load step %d took %d ms" % (plugin.loading, took))
        continue
    if start is None:
        start = time.ticks_ms()
        last_report = start
        print("first game frame took %d ms" % took)
        continue
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    frames += 1
    total += took
    worst = max(worst, took)
    all_frames += 1
    all_total += took
    all_worst = max(all_worst, took)
    if shot < len(SHOTS) and elapsed > SHOTS[shot]:
        with open("/remote/cap/out/play_%02d.raw" % shot, "wb") as fh:
            fh.write(memoryview(screen))
        shot += 1
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        g = plugin.game
        G = plugin.parts["game"]
        print("%5.1fs battle %d %-6s foes %d shots %d motes %d | %4.1f fps, mean %d ms, worst %d ms" % (
            elapsed / 1000, g.battle, G.STATE_NAMES[g.state], len(g.foes), len(g.shots),
            plugin.art.motes[0], frames / 5.0, total // max(1, frames), worst))
        frames = 0
        total = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
gc.collect()
print("all: %d frames, mean %d ms, worst %d ms, free %d kB" % (
    all_frames, all_total // max(1, all_frames), all_worst, gc.mem_free() // 1024))
print("CAPTURE DONE")
