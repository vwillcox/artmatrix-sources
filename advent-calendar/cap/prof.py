# Times the parts of a zoom frame on the board. Reads only.
import os
import sys
import time

os.chdir("/")
sys.path.append("/")
exec(open("/remote/tools/sdmount.py").read())
import plugin_config  # noqa: E402

_real = plugin_config.plugin_config
plugin_config.plugin_config = lambda n, d: dict(_real(n, d), test="on", pretend="2026-12-04T09:00")
p = __import__("/remote/build/advent_calendar")
S = p.S
for _ in range(80):
    p.update()


def timed(label, job, n=30):
    t = time.ticks_us()
    for _ in range(n):
        job()
    print("%-22s %6.2f ms" % (label, time.ticks_diff(time.ticks_us(), t) / n / 1000))


timed("closed_door cal", lambda: p.closed_door(S.cal, 9), 10)
timed("closed_door screen", lambda: p.closed_door(screen, 9), 10)
timed("hole cal", lambda: p.hole(S.cal, 2, S.thumbs.get(2)), 10)
timed("flap cal", lambda: p.flap(S.cal, 2), 10)
timed("flap screen", lambda: p.flap(screen, 2), 10)
timed("one shape screen", lambda: screen.shape(shape.custom([vec2(10, 10), vec2(10, 30), vec2(3, 32), vec2(3, 8)])), 10)
timed("one shape cal", lambda: S.cal.shape(shape.custom([vec2(10, 10), vec2(10, 30), vec2(3, 32), vec2(3, 8)])), 10)
timed("rect cal 20x20", lambda: S.cal.rectangle(10, 10, 20, 20), 10)
timed("rect screen 20x20", lambda: screen.rectangle(10, 10, 20, 20), 10)
timed("draw_calendar", lambda: p.draw_calendar(1234, 20), 20)
p.show_door = 4
timed("zoomed(1)", lambda: p.zoomed(1, 1234), 20)
print("PROF DONE")
