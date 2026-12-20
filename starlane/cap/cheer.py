# Runs the built plugin (build/starlane, the .mpy the board would run) with "Use the
# CheerLights colour" on, over the mount, for a while: frame times every 5 s, the frames
# that read the feed, and one frame saved once the colour is in. Nothing is written to
# the board; the career goes to cap/out on this computer.
#   TIME=120 cap/run.sh cheer.py
import gc
import sys
import time

import network

sys.path.append("/")
w = network.WLAN(network.STA_IF)
if not w.isconnected():
    import wifi  # the firmware's own, which reads config.py

    wifi.connect(timeout=20)
print("wifi connected:", w.isconnected())

import plugin_config  # noqa: E402

_real = plugin_config.plugin_config


def forced(name, defaults):
    out = _real(name, defaults)
    out["cheer"] = "on"
    return out


plugin_config.plugin_config = forced
plugin = __import__("/remote/build/starlane")
plugin.SAVE = "/remote/cap/out/career.json"
print("cheer:", plugin.cheer)

SECONDS = 75
start = time.ticks_ms()
last_report = start
frames = worst = 0
poll_frames = []  # (seconds, ms, mode) of each frame that worked on the feed
saved = False
frame = bytearray(128 * 128 * 4)
while True:
    f = plugin.K.feed
    busy0 = f is not None and f.busy
    next0 = f.next_at if f is not None else -1
    t0 = time.ticks_ms()
    plugin.update()
    took = time.ticks_diff(time.ticks_ms(), t0)
    elapsed = time.ticks_diff(time.ticks_ms(), start)
    g = plugin.game
    if g is not None:
        frames += 1
        worst = max(worst, took)
        f2 = plugin.K.feed
        if f2 is not None and (f is None or busy0 or f2.busy or f2.next_at != next0):
            poll_frames.append((elapsed / 1000, took, g.mode))
        if not saved and f2 is not None and (f2.hex is not None) and plugin.K.painted == f2.serial and g.mode == "flight":
            frame[:] = memoryview(screen)
            with open("/remote/cap/out/cheer.raw", "wb") as fh:
                fh.write(frame)
            saved = True
            print("frame saved at %.1fs, colour %s, GREEN now %s" % (
                elapsed / 1000, f2.name, plugin.parts["view"].GREEN))
    if time.ticks_diff(time.ticks_ms(), last_report) > 5000:
        what = "loading" if g is None else g.mode
        print("%5.1fs %-8s %4.1f fps, worst frame %d ms" % (elapsed / 1000, what, frames / 5.0, worst))
        frames = worst = 0
        last_report = time.ticks_ms()
    if elapsed > SECONDS * 1000:
        break
f = plugin.K.feed
print("feed:", None if f is None else ((f.hex is not None), f.name, f.serial, f.busy))
for p in poll_frames[:40]:
    print("feed frame %5.1fs %3d ms %s" % p)
print("CAPTURE DONE")
