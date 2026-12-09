# Runs Seaside on the board from this computer (over mpremote mount) for about 40 s: frame
# times every 5 s, with each kernel's share, two screenshots to cap/out/*.raw, and a 3 s
# pause half way so the next update() is a new visit (a new scene, drawn in full).
# Nothing is written to the board. Start it with cap/run.sh.
import time
import gc

SECONDS = 40

plugin = __import__("/remote/seaside")
spent = {}


def timed(name, fn):
    def wrapped(*a):
        t = time.ticks_us()
        out = fn(*a)
        spent[name] = spent.get(name, 0) + time.ticks_diff(time.ticks_us(), t)
        return out
    return wrapped


start = time.ticks_ms()
last_report = start
frames = total = worst = 0
shots = 0
paused = False
wrapped = False
while True:
    t0 = time.ticks_us()
    plugin.update()
    took = time.ticks_diff(time.ticks_us(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if plugin.cur is None:
        print("load/build step: %d us" % took)
        continue
    if not wrapped:
        K = plugin.K
        for name in ("fronts", "water", "sky_comp", "copy_rect", "sprite"):
            setattr(K, name, timed(name, getattr(K, name)))
        wrapped = True
    frames += 1
    total += took
    worst = max(worst, took)
    if shots < 2 and elapsed > (12000 if shots == 0 else 30000):
        with open("/remote/cap/out/shot_%d.raw" % shots, "wb") as fh:
            fh.write(memoryview(screen))
        shots += 1
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        parts = ", ".join("%s %.1f" % (k, v / 1000 / frames) for k, v in sorted(spent.items()))
        print("%5.1fs %4.1f fps, mean %.1f ms, worst %.1f ms (%s) skip=%d next ready=%s" % (
            elapsed / 1000, frames / 5.0, total / 1000 / frames, worst / 1000, parts,
            plugin.cur.T[K.P + K.P_SKIP], plugin.nxt is not None and plugin.nxt.ready))
        frames = total = worst = 0
        spent.clear()
        last_report = time.ticks_ms()
    if not paused and elapsed > 20000:
        print("off screen for 3 s: the next frame starts a new scene")
        time.sleep_ms(3000)
        paused = True
    if elapsed > SECONDS * 1000:
        break
print("free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
