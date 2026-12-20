# Looks for the slow frame early in the door's swing: one visit with the date pretended (DAY,
# default 13), every frame's time and phase kept, a collection spotted by a new object's address
# dropping (the heap fills upwards between collections, so the address step is also roughly the
# bytes a frame allocated), and the slowest call of some parts in each phase. Reads only.
# Start it with: DAY=13 cap/run.sh hitch.py
import gc
import os
import sys
import time
from array import array

os.chdir("/")
sys.path.append("/")
exec(open("/remote/tools/sdmount.py").read())
try:
    DAY  # noqa: B018
except NameError:
    DAY = 0
DAY = DAY or 13
forced = {"test": "on", "pretend": "2026-12-%02dT09:00" % DAY}
import plugin_config  # noqa: E402

_real = plugin_config.plugin_config


def _forced(name, defaults):
    out = dict(_real(name, defaults))
    out.update(forced)
    return out


plugin_config.plugin_config = _forced
import micropython  # noqa: E402

GCS = array("i", [0])  # collections so far, counted by finalisers


class Sentinel:
    def __del__(self):
        GCS[0] += 1


def arm():
    for _ in range(3):
        Sentinel()


print("gc threshold", gc.threshold())
gc.collect()
plugin = __import__("/remote/build/advent_calendar")
arm()
gc.collect()
print("finaliser counter works:", GCS[0] > 0)
arm()
t = time.ticks_us()
gc.collect()
print("gc.collect with the plugin in: %d us" % time.ticks_diff(time.ticks_us(), t))
micropython.mem_info()
arm()

NAMES = ("hold", "zoom", "wait", "swing", "grow", "film", "shrink", "unzoom", "number")
parts = {}  # (name, phase): slowest us


def _timing(mod, name):
    fn = getattr(mod, name)

    def wrapped(*a):
        t0 = time.ticks_us()
        r = fn(*a)
        dt = time.ticks_diff(time.ticks_us(), t0)
        key = name + "@" + NAMES[plugin.phase]
        if dt > parts.get(key, 0):
            parts[key] = dt
        return r
    setattr(mod, name, wrapped)


for _n in ("zoomed", "swing", "decode", "film_step", "test_mark", "on_screen", "glow_door", "draw_calendar", "opening"):
    _timing(plugin, _n)
_timing(plugin.K, "bulbs")

N = 3000
took = array("i", [0] * N)
ph = array("b", [0] * N)
pt = array("i", [0] * N)
step = array("i", [0] * N)
i = 0
g0 = GCS[0]
start = time.ticks_ms()
while time.ticks_diff(time.ticks_ms(), start) < 11000 and i < N:
    t0 = time.ticks_us()
    plugin.update()
    took[i] = time.ticks_diff(time.ticks_us(), t0)
    if GCS[0] != g0:
        step[i] = GCS[0] - g0
        g0 = GCS[0]
        arm()
    ph[i] = plugin.phase
    pt[i] = time.ticks_diff(time.ticks_ms(), plugin.phase_at)
    i += 1
    time.sleep_ms(1)
print("frames", i, "film stalls", plugin.stalls)
for p in range(9):
    xs = sorted(took[j] for j in range(i) if ph[j] == p)
    if not xs:
        continue
    print("%-6s %4d frames: mean %5.1f ms, 95%% %5.1f, worst %5.1f" % (
        NAMES[p], len(xs), sum(xs) / len(xs) / 1000, xs[len(xs) * 95 // 100] / 1000, xs[-1] / 1000))
print("collections (phase, ms in, frame ms):", [(NAMES[ph[j]], pt[j], took[j] // 1000) for j in range(i) if step[j]])
micropython.mem_info()
print("frames over 20 ms:", [(NAMES[ph[j]], pt[j], took[j] // 1000, step[j]) for j in range(i) if took[j] > 20000])
print("swing frames (ms in, ms):", [(pt[j], took[j] // 100 / 10) for j in range(i) if ph[j] == 3][:12])
print("slowest parts (us):", sorted(parts.items()))
t = time.ticks_us()
gc.collect()
print("gc.collect after the visit: %d us" % time.ticks_diff(time.ticks_us(), t))
print("HITCH DONE")
