# Times the pieces of the 30 s light update on the installed copy, to find its slow frame:
# light_now() (sun and moon, then the Light), the scene's key for it, and a garbage
# collection, each a few times. Nothing is written to the board. Start it with:
#   cap/run.sh lighttime.py
import gc
import time

plugin = __import__("/lib/plugins/seaside")
plugin.cfg["sun"] = "local"  # in memory only
start = time.ticks_ms()
while plugin.cur is None and time.ticks_diff(time.ticks_ms(), start) < 30000:
    plugin.update()
SUN = plugin.SUN
S = plugin.S


def timed(label, fn, n=3):
    out = []
    for _ in range(n):
        a = gc.mem_alloc()
        t0 = time.ticks_us()
        fn()
        out.append("%.1f ms/%d B" % (time.ticks_diff(time.ticks_us(), t0) / 1000, gc.mem_alloc() - a))
    print("%-22s %s" % (label, ", ".join(out)))


t = time.time()
lat, lng = SUN.place(getattr(plugin, "weather", None))
timed("solar()", lambda: SUN.solar(t, lat, lng))
timed("moon()", lambda: SUN.moon(t, lat, lng))
timed("SUN.light()", lambda: SUN.light(t, lat, lng))
timed("plugin.light_now()", plugin.light_now)
L = plugin.light_now()
import sys
print("weather is %s, config module loaded: %s" % (
    "False" if plugin.weather is False else ("None" if plugin.weather is None else "a place"),
    "config" in sys.modules))
timed("SUN.place(weather)", lambda: SUN.place(plugin.weather))
timed("plugin_config(weather)", lambda: plugin.plugin_config("weather", {"lat": None, "lng": None}))
timed("cur.key(L)", lambda: plugin.cur.key(L))
gc.collect()
timed("gc.collect() (clean)", gc.collect, 2)
junk = [bytearray(64) for _ in range(3000)]
junk = None
timed("gc.collect() (dirty)", gc.collect, 1)
print("free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
