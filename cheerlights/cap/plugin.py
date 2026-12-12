# Runs CheerLights Scenes on the board from this computer (over mpremote mount), from
# build/cheerlights (the .mpy files the board would run): each scene for SECONDS, its frame
# times (mean and worst, leaving out its first second), then one frame of it saved to
# cap/out/<scene>.raw. The real feed is read, over the board's Wi-Fi. Nothing is written to
# the board. Start it with cap/run.sh; THEMES below chooses the scenes.
import gc
import os
import sys
import time

SECONDS = 8
THEMES = ("snow", "lights", "bulbs", "tree", "globe", "street", "fire", "fireworks", "lava", "glow", "earth", "disco")
try:
    # cap/themes.txt, if there is one, picks some: "lava fire"
    with open("/remote/cap/themes.txt") as fh:
        THEMES = tuple(fh.read().split())
except OSError:
    pass

# as the firmware runs: from /, so config and plugin_config are found
os.chdir("/")
sys.path.append("/")

import network  # noqa: E402

w = network.WLAN(network.STA_IF)
print("wifi connected:", w.isconnected())
if not w.isconnected():
    import wifi  # noqa: E402  the firmware's own, which reads config.py

    wifi.connect(timeout=20)
    print("wifi connected now:", w.isconnected())

gc.collect()
free0 = gc.mem_free()
t = time.ticks_ms()
plugin = __import__("/remote/build/cheerlights")
print("import %d ms, heap used %d kB" % (time.ticks_diff(time.ticks_ms(), t), (free0 - gc.mem_free()) // 1024))

for name in THEMES:
    plugin.theme_choice = name
    start = time.ticks_ms()
    times = []
    first = None
    while time.ticks_diff(time.ticks_ms(), start) < SECONDS * 1000:
        t0 = time.ticks_us()
        plugin.update()
        took = time.ticks_diff(time.ticks_us(), t0)
        if first is None:
            first = took
        elif time.ticks_diff(time.ticks_ms(), start) > 1000:
            times.append(took)
    times.sort()
    print("%-9s first %4d ms, then mean %5.1f ms, 95%% %5.1f, worst %5.1f over %d frames" % (
        name, first // 1000, sum(times) / len(times) / 1000, times[len(times) * 95 // 100] / 1000,
        times[-1] / 1000, len(times)))
    with open("/remote/cap/out/%s.raw" % name, "wb") as fh:
        fh.write(memoryview(screen))
    plugin.last = time.ticks_ms()  # the save took a while: don't count it as off screen

f = plugin.FEED
print("feed ok:", f.ok, "colours:", len(f.history), "newest:", f.history[0][1] if f.history else None)
gc.collect()
print("free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
