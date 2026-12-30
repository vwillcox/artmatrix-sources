# Runs New Year Countdown on the board from this computer (over mpremote mount), from
# build/new_year_countdown, in its demo: the last 33 s and the fireworks. Prints frame times
# by stage and saves a few frames to cap/out. Nothing is written to the board. Start it with
# cap/run.sh.
import gc
import os
import sys
import time

os.chdir("/")
sys.path.append("/")
import network  # noqa: E402

w = network.WLAN(network.STA_IF)
if not w.isconnected():
    import wifi  # noqa: E402

    wifi.connect(timeout=20)
print("wifi connected:", w.isconnected())
import plugin_config  # noqa: E402

_real = plugin_config.plugin_config
plugin_config.plugin_config = lambda name, d: dict(d, demo="on")
t = time.ticks_ms()
plugin = __import__("/remote/build/new_year_countdown")
print("import %d ms" % time.ticks_diff(time.ticks_ms(), t))
print("skyline:", plugin.city_now)
plugin_config.plugin_config = _real

STAGES = ((3000, "33-31"), (13000, "30-21"), (23000, "20-11"), (28000, "10-6"), (33000, "5-1"), (37000, "launch"), (58000, "show"))
SHOTS = (500, 15000, 24500, 29500, 35000, 45000)
shots = [bytearray(65536) for _ in SHOTS]
times = [[] for _ in STAGES]
gc.collect()
k = 0
start = time.ticks_ms()
while True:
    now = time.ticks_diff(time.ticks_ms(), start)
    if now >= STAGES[-1][0]:
        break
    t0 = time.ticks_us()
    plugin.update()
    took = time.ticks_diff(time.ticks_us(), t0)
    for i, (end, _name) in enumerate(STAGES):
        if now < end:
            times[i].append(took)
            break
    if k < len(SHOTS) and now >= SHOTS[k]:
        shots[k][:] = memoryview(screen)
        k += 1
    time.sleep_ms(4)
for (_end, name), xs in zip(STAGES, times):
    xs.sort()
    if xs:
        print("%-7s mean %5.1f ms, 95%% %5.1f, worst %5.1f over %d frames" % (
            name, sum(xs) / len(xs) / 1000, xs[len(xs) * 95 // 100] / 1000, xs[-1] / 1000, len(xs)))
print("colours, newest first:", [h[1] for h in plugin.FEED.history[:10]])
for i, ms in enumerate(SHOTS[:k]):
    with open("/remote/cap/out/f%05d.raw" % ms, "wb") as fh:
        fh.write(shots[i])
print("CAPTURE DONE")
