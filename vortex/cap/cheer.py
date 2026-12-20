# Times Vortex on the board with "Use the CheerLights colour" on: runs the plugin from this
# computer (over mpremote mount) for SECONDS, prints frame times, the frames that polled
# the feed, the colour read and one screenshot to cap/out/cheer_00.raw once the tube has
# taken it. Nothing is written to the board. Start it with: TIME=75 cap/run.sh cheer.py
import gc
import os
import sys
import time

SECONDS = 50

os.chdir("/")
sys.path.append("/")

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

plugin = __import__("/remote/vortex")
plugin.SAVE = "/remote/cap/out/games.json"
print("cheer:", plugin.cheer)
start = time.ticks_ms()
last_report = start
frames = total = worst = 0
all_frames = all_total = 0
polls = []
worst_all = []
shot = False
while True:
    f0 = plugin.K.feed
    before = f0 is not None and f0.busy
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    g = plugin.game
    if g is None:
        print("load step %d took %d ms" % (plugin.loading, took))
        continue
    f = plugin.K.feed
    G = plugin.parts["game"]
    state = "ladder" if plugin.ladder_t >= 0 else G.STATE_NAMES[g.state]
    if before or (f is not None and f.busy) or (f0 is None and f is not None):
        polls.append((elapsed, took, state))
    if f is not None and (f.hex is not None) and not shot and g.state == G.PLAY:
        with open("/remote/cap/out/cheer_00.raw", "wb") as fh:
            fh.write(memoryview(screen))
        shot = True
        print("%5.1fs colour %s, pair %s, screenshot saved" % (elapsed / 1000, f.name, plugin.pair))
    frames += 1
    total += took
    worst = max(worst, took)
    all_frames += 1
    all_total += took
    worst_all.append((took, elapsed, state))
    worst_all.sort(reverse=True)
    del worst_all[5:]
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        print("%5.1fs L%d %-6s mean %d ms, worst %d ms, feed %s" % (
            elapsed / 1000, g.level, state, total // max(1, frames), worst,
            "none" if f is None else ("busy" if f.busy else ("known" if (f.hex is not None) else "waiting"))))
        frames = total = worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
print("overall mean %.1f ms over %d frames" % (all_total / all_frames, all_frames))
print("poll frames (s, ms, state):", ["%.1f %d %s" % (e / 1000, t, s) for e, t, s in polls])
print("worst frames (ms, s, state):", ["%d %.1f %s" % (t, e / 1000, s) for t, e, s in worst_all])
f = plugin.K.feed
print("feed:", None if f is None else ((f.hex is not None), f.name), "free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
