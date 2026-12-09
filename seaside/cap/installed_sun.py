# Checks the installed copy (/lib/plugins/seaside, with the .mpy files) following the real day:
# the "local" setting is switched on in memory only, with the board's own clock and location,
# then 12 s of update(), frame times, the sun's height now, and one screenshot to
# cap/out/installed_sun.raw. Nothing is written to the board. Start it with:
#   cap/run.sh installed_sun.py
import time

plugin = __import__("/lib/plugins/seaside")
plugin.cfg["sun"] = "local"  # in memory only
sun = __import__("/lib/plugins/seaside/sun")
start = time.ticks_ms()
frames = total = worst = 0
shot = False
while time.ticks_diff(time.ticks_ms(), start) < 12000:
    t0 = time.ticks_us()
    plugin.update()
    took = time.ticks_diff(time.ticks_us(), t0)
    if plugin.cur is None or plugin.fade or getattr(plugin, "dark", False):
        continue
    frames += 1
    total += took
    worst = max(worst, took)
    if not shot and time.ticks_diff(time.ticks_ms(), start) > 9000:
        with open("/remote/cap/out/installed_sun.raw", "wb") as fh:
            fh.write(memoryview(screen))
        shot = True
g = time.gmtime()
w = getattr(plugin, "weather", None)
lat, lng = sun.place(w)
print("place from %s, sun now %+.1f deg" % ("the weather settings" if w else "the time zone",
                                           sun.solar(time.time(), lat, lng)[0]))
print("board clock %04d-%02d-%02d %02d:%02d UTC" % g[:5])
print("installed copy, following the day: %d frames, mean %.1f ms, worst %.1f ms, crashes %d" % (
    frames, total / 1000 / max(frames, 1), worst / 1000, len(plugin.crashes)))
print("CAPTURE DONE")
