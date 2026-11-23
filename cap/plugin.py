# Runs the real Coast Road plugin on the board for about 30 s from this computer (over
# mpremote mount), printing the mean and worst frame time every 5 s and saving three
# screenshots to cap/out/play_0*.raw. The record of games and any error log go to
# cap/out on this computer: nothing is written to the board.
#   TIME=75 cap/run.sh plugin.py      then: uv run --with pillow python tools/sheet.py play_
import time

SECONDS = 30
SHOTS = (10000, 18000, 26000)

plugin = __import__("/remote/coast_road")
plugin.SAVE = "/remote/cap/out/games.json"  # errors.txt lands beside it
start = time.ticks_ms()
last_report = start
frames = 0
total = 0
worst = 0
shot = 0
while True:
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if plugin.game is None or plugin.art is None:
        print("load step %d took %d ms" % (plugin.loading, took))
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    if shot < len(SHOTS) and elapsed > SHOTS[shot]:
        with open("/remote/cap/out/play_%02d.raw" % shot, "wb") as fh:
            fh.write(memoryview(screen))
        shot += 1
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        g = plugin.game
        print("%5.1fs stage %d %-5s %4.1f fps, mean %d ms, worst %d ms" % (
            elapsed / 1000, g.stage, plugin.parts["game"].STATE_NAMES[g.state], frames / 5.0,
            total // max(1, frames), worst))
        frames = 0
        total = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
print("CAPTURE DONE")
