# Runs the real plugin (its update(), as main.py would) on the board for a while from
# this computer, timing frames and saving one every few seconds to cap/out/play_*.raw.
# The career is saved to cap/out on this computer; nothing is written to the board.
import time
import gc

plugin = __import__("/remote/starlane")
plugin.SAVE = "/remote/cap/out/career.json"
frame = bytearray(128 * 128 * 4)
start = time.ticks_ms()
last_report = start
next_shot = 0
frames = 0
worst = 0
n = 0
SECONDS = 40
while True:
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if plugin.game is not None:
        frames += 1
        worst = max(worst, took)
    if elapsed > next_shot and plugin.game is not None:
        g = plugin.game
        frame[:] = memoryview(screen)
        with open("/remote/cap/out/play_%02d.raw" % n, "wb") as fh:
            fh.write(frame)
        n += 1
        next_shot = elapsed + 2500
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        g = plugin.game
        sp = plugin.parts.get("space")
        what = "loading"
        if g is not None:
            what = g.mode + ("/" + sp.PHASE_NAMES[g.w.phase] if g.mode == "flight" else "")
        print("%5.1fs %-18s %4.1f fps, worst frame %d ms, free %d kB" % (
            elapsed / 1000, what, frames / 5.0, worst, gc.mem_free() // 1024))
        frames = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
    if plugin.game is None:
        print("load step %d took %d ms" % (plugin.loading, took))
print("CAPTURE DONE")
