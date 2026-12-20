# Runs Rock Clock on the board from this computer (over mpremote mount), from
# build/rock_clock (the .mpy the board would run), with the CheerLights switch forced on,
# for 75 seconds so a minute always turns: frame times every 5 s, the frame that first
# reads the feed, and the colour read. Nothing is written to the board. Start it with
# cap/run.sh cheer.py
import gc
import os
import sys
import time

SECONDS = 75
sys.path.append("/")  # the firmware's config module, which timezones reads

try:
    print("installed:", sorted((n, os.stat("/lib/plugins/rock_clock/" + n)[6]) for n in os.listdir("/lib/plugins/rock_clock")))
except OSError as e:
    print("installed: none", e)
st = os.statvfs("/")
print("flash free %d kB" % (st[0] * st[3] // 1024))

import network  # noqa: E402

w = network.WLAN(network.STA_IF)
if not w.isconnected():
    import wifi  # noqa: E402  the firmware's own, which reads config.py

    wifi.connect(timeout=20)
print("wifi connected:", w.isconnected())

import plugin_config  # noqa: E402

_real = plugin_config.plugin_config


def forced(name, defaults):
    out = dict(_real(name, defaults))
    out["cheer"] = "on"
    return out


plugin_config.plugin_config = forced
t0 = time.ticks_ms()
plugin = __import__("/remote/build/rock_clock")
print("import %d ms, cheer %s" % (time.ticks_diff(time.ticks_ms(), t0), plugin.cheer))
plugin.error_log = lambda: "/remote/cap/out/errors.txt"
start = last_report = time.ticks_ms()
frames = total = worst = slow = 0
had_feed = False
colour = None
while True:
    a = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), a)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    if plugin.world is None:
        print("load step %d took %d ms" % (plugin.loading, took))
        continue
    f = plugin.K.feed
    if f is not None and not had_feed:
        had_feed = True
        print("%5.1fs first poll frame %d ms" % (elapsed / 1000, took))
    if f is not None and (f.hex is not None) and f.name != colour:
        colour = f.name
        print("%5.1fs colour read %s" % (elapsed / 1000, colour))
    frames += 1
    total += took
    worst = max(worst, took)
    slow += took > 40
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        print("%5.1fs %s mean %d ms, worst %d ms, >40 ms %d, digit %s, feed busy %s" % (
            elapsed / 1000, plugin.face.text(), total // max(1, frames), worst, slow,
            plugin.art.c["digit"], f is not None and f.busy))
        frames = total = worst = slow = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
wd = plugin.world
print("deaths %d, missed minutes %d, free %d kB" % (wd.deaths, wd.forced, gc.mem_free() // 1024))
print("CAPTURE DONE")
