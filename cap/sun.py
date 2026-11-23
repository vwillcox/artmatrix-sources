# Runs Seaside on the board following the day, through seven moments of midsummer in
# London: noon, an hour before sunset, sunset, 40 minutes after, midnight, half an hour
# before sunrise and sunrise; then a November night as the moon sets into the sea. Each moment is forced through sun.FORCE, given time to relight
# (2-4 s), then timed for 4 s of update(): one line each, with how long the relight took and
# the frame times (the relight's slow frames left out), and a screenshot
# to cap/out/sun_<name>.raw. The "local" setting is switched on in memory only: nothing is
# written to the board. Start it with: TIME=110 cap/run.sh sun.py (about 70-85 s).
# Then the contact sheet: uv run --with pillow python tools/sun_sheet.py
import gc
import sys
import time

LAT, LNG = 51.5, -0.13  # London
# The clock times are UTC (BST is UTC+1), found with sun.solar() on a PC: on 21 June 2026
# the sun is highest at 12:02:20, sets (its centre 0.83 degrees under the horizon) at
# 20:21:31 and rises next morning at 03:43:23. The seconds are made on the board with
# time.mktime, as the board's epoch isn't the PC's.
MOMENTS = (
    ("noon", (2026, 6, 21, 12, 2, 20)),  # the sun at its highest, 13:02 BST
    ("golden", (2026, 6, 21, 19, 21, 31)),  # an hour before sunset
    ("sunset", (2026, 6, 21, 20, 21, 31)),
    ("twilight", (2026, 6, 21, 21, 1, 31)),  # 40 minutes after sunset
    ("midnight", (2026, 6, 21, 23, 0, 0)),  # 00:00 BST
    ("dawn", (2026, 6, 22, 3, 13, 23)),  # half an hour before sunrise
    ("sunrise", (2026, 6, 22, 3, 43, 23)),
    # a third-lit waxing moon sets at 21:02:20 on 15 November 2026 (its centre 0.83 degrees
    # under the horizon, by sun.moon()): half of it in the sea, low in the west (right)
    ("moonset", (2026, 11, 15, 21, 2, 20)),
)
SETTLE = (2000, 4000)  # ms after each change, at least and at most, before the timing
RUN = 4000  # ms of frames timed for each moment
STOP = 95000  # ms: skip what's left rather than run on past cap/run.sh's timeout


def utc(when):
    y, mo, d, h, mi, s = when
    return time.mktime((y, mo, d, h, mi, s, 0, 0))


def settled():
    # the new light is in: not black, not fading, and the scene showing isn't still being
    # relit a step a frame (a small change is relit live, with no fade)
    p = plugin
    return (p.cur is not None and p.fade == 0 and not getattr(p, "dark", False)
            and not (getattr(p, "rgen", None) is not None and getattr(p, "rscene", None) is p.cur))


def moment(name, when):
    t = utc(when)
    sun.FORCE = (t, LAT, LNG)  # a new tuple: the plugin relights at its next update()
    t0 = time.ticks_ms()
    lit = -1  # ms until the new light was in
    while True:
        plugin.update()
        waited = time.ticks_diff(time.ticks_ms(), t0)
        if settled():
            if lit < 0:
                lit = waited
        else:
            lit = -1
        if waited > SETTLE[1] or waited > SETTLE[0] and lit >= 0:
            break
    gc.collect()
    frames = total = worst = 0
    t0 = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t0) < RUN:
        a = time.ticks_us()
        plugin.update()
        took = time.ticks_diff(time.ticks_us(), a)
        frames += 1
        total += took
        worst = max(worst, took)
    ok = settled()
    with open("/remote/cap/out/sun_%s.raw" % name, "wb") as fh:
        fh.write(memoryview(screen))
    K = plugin.K
    print("%-8s %02d:%02d UTC  sun %+5.1f, moon %+5.1f deg  relit %s  %4.1f fps, mean %.1f ms, worst %.1f ms, skip=%d%s" % (
        name, when[3], when[4], sun.solar(t, LAT, LNG)[0], sun.moon(t, LAT, LNG)[0],
        "%.1f s" % (lit / 1000) if lit >= 0 else "> %d s" % (SETTLE[1] // 1000), frames * 1000 / RUN,
        total / 1000 / max(frames, 1), worst / 1000, plugin.cur.T[K.P + K.P_SKIP],
        "" if ok else "  (still relighting at the screenshot)"))


start = time.ticks_ms()
sun = __import__("/remote/seaside/sun")  # the same module the plugin imports
plugin = __import__("/remote/seaside")
plugin.cfg["sun"] = "local"  # in memory only, as if chosen on the settings page
plugin.sun_mode = "local"
sun.FORCE = (utc(MOMENTS[0][1]), LAT, LNG)  # so the first scene is built in the first light
print("Seaside following the day: London %.2f, %.2f, 21-22 June 2026" % (LAT, LNG))

while plugin.cur is None and time.ticks_diff(time.ticks_ms(), start) < 40000:
    plugin.update()
if plugin.cur is None:
    print("the first scene wasn't up after 40 s, stopping")
else:
    print("first scene up after %.1f s" % (time.ticks_diff(time.ticks_ms(), start) / 1000))
    for key in sys.modules:
        if key.endswith("sun") and sys.modules[key] is not sun:
            print("warning: the plugin has its own %s, FORCE may be ignored" % key)
    # keep the one scene throughout, so the screenshots differ only in the light: saving a
    # screenshot over the mount can stall long enough to look like coming back on screen
    plugin.BACK = 600000
    for name, when in MOMENTS:
        if time.ticks_diff(time.ticks_ms(), start) > STOP - SETTLE[1] - RUN - 2000:
            print("%-8s skipped, out of time" % name)
            continue
        moment(name, when)
    if plugin.crashes:
        print("crashes: %d, see seaside/errors.txt here" % len(plugin.crashes))

sun.FORCE = None
gc.collect()
print("%.1f s in all, free %d kB" % (time.ticks_diff(time.ticks_ms(), start) / 1000, gc.mem_free() // 1024))
print("CAPTURE DONE")
