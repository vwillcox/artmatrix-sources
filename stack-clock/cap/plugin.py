# Runs Stack Clock on the board for 70 seconds from this computer (over mpremote mount), so
# a minute always turns. Times frames, and saves screenshots to cap/out as the bar waits
# (sc_00), just after it lands (sc_01) and once the new digit is built (sc_02).
# Nothing is written to the board: its error log is sent here too. cap/cheer.py runs it
# from build/stack_clock (the .mpy the board runs) with the CheerLights colour switched on.
import sys
import time
import gc

sys.path.append("/")  # the firmware's config module, which timezones reads (nothing is printed from it)

SECONDS = 70

CHEER = globals().get("CHEER", False)
if CHEER:
    import network

    if not network.WLAN(network.STA_IF).isconnected():
        import wifi  # the firmware's own, which reads config.py

        wifi.connect(timeout=20)
    print("wifi connected:", network.WLAN(network.STA_IF).isconnected())
    import plugin_config

    _real = plugin_config.plugin_config

    def _forced(name, defaults):
        out = _real(name, defaults)
        out["cheer"] = "on"
        return out

    plugin_config.plugin_config = _forced
    plugin = __import__("/remote/build/stack_clock")
    plugin_config.plugin_config = _real
    print("cheer", plugin.cheer)
    seen = 0
else:
    plugin = __import__("/remote/stack_clock")
plugin.error_log = lambda: "/remote/cap/out/errors.txt"
start = time.ticks_ms()
last_report = start
frames = 0
total = 0
worst = 0
saved = 0
landed_at = None


def save(n):
    with open("/remote/cap/out/sc_%02d.raw" % n, "wb") as fh:
        fh.write(memoryview(screen))


while True:
    t0 = time.ticks_ms()
    had = plugin.pending is not None
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if plugin.art is None:
        print("load step %d took %d ms" % (plugin.loading, took))
        continue
    if CHEER and plugin.K.feed is not None and plugin.K.feed.serial != seen:
        seen = plugin.K.feed.serial
        print("%5.1fs colour %s, that frame %d ms" % (elapsed / 1000, plugin.K.feed.colour, took))
    elif CHEER and took > 40:
        print("%5.1fs slow frame %d ms, feed busy %s" % (elapsed / 1000, took, plugin.K.feed is not None and plugin.K.feed.busy))
    frames += 1
    total += took
    worst = max(worst, took)
    w = plugin.well
    p = w.piece
    if saved == 0 and p is not None and p.bar and plugin.pending is not None:
        if time.ticks_diff(plugin.pending[0], time.ticks_ms()) < 900:
            save(0)
            saved = 1
    elif saved == 1 and had and plugin.pending is None:
        landed_at = time.ticks_ms()
        saved = 2
    elif saved == 2 and time.ticks_diff(time.ticks_ms(), landed_at) > 450:
        save(1)
        saved = 3
    elif saved == 3 and time.ticks_diff(time.ticks_ms(), landed_at) > 4500:
        save(2)
        saved = 4
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        f = plugin.face
        print("%5.1fs %s mean %d ms, worst %d ms, flying %d, well rows %d, sparks %d, free %d kB" % (
            elapsed / 1000, f.text(), total // max(1, frames), worst, len(f.flying), max(w.heights()),
            plugin.art.sparks[0], gc.mem_free() // 1024))
        frames = 0
        total = 0
        worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
print("lines %d, top-outs %d, minutes without the bar %d" % (w.lines, w.tops, plugin.missed))
print("CAPTURE DONE")
