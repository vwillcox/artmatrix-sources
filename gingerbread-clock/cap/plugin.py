# Runs Gingerbread Clock on the board from this computer (over mpremote mount), from
# build/gingerbread_clock (the .mpy the board would run), in demo mode with the CheerLights
# colour on, for SECONDS: frame times overall, while idle and while icing is going on,
# the worst frames, and a few frames saved to cap/out/f<ms>.raw. Checks the palette PNG
# decoded as on this computer. Nothing is written to the board. Start it with cap/run.sh.
import gc
import os
import sys
import time

SECONDS = 45
SHOTS = (500, 6000, 7000, 22000, 30000, 38000, 61000, 90000)
try:
    with open("/remote/cap/settings.txt") as fh:  # optional: "demo=off seconds=150 ..."
        EXTRA = dict(kv.split("=") for kv in fh.read().split())
except OSError:
    EXTRA = {}
SECONDS = int(EXTRA.pop("seconds", SECONDS))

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
    out = dict(defaults)
    out.update({"demo": "on", "cheer": "on"})
    out.update(EXTRA)
    return out


plugin_config.plugin_config = forced

gc.collect()
free0 = gc.mem_free()
t = time.ticks_ms()
plugin = __import__("/remote/build/gingerbread_clock")
print("import %d ms, heap used %d kB" % (time.ticks_diff(time.ticks_ms(), t), (free0 - gc.mem_free()) // 1024))
plugin_config.plugin_config = _real

# the palette PNG: alpha and red sums as the PC decodes them
WANT = {"bead": (4742, 4294), "man0": (71786, 35449), "bag": (98070, 46327), "s20": (731, 139)}
for name, want in WANT.items():
    if name not in plugin.SPR:
        print("sprite missing:", name)
        continue
    b = bytes(memoryview(plugin.SPR[name][0]))
    a = r = 0
    for i in range(0, len(b), 4):
        r += b[i]
        a += b[i + 3]
    print("sprite %s alpha %d red %d (PC %d %d)" % (name, a, r, want[0], want[1]))

shots = [bytearray(65536) for _ in SHOTS]
idle, busy = [], []
worst = []
start = time.ticks_ms()
k = 0
while True:
    now = time.ticks_diff(time.ticks_ms(), start)
    if now > SECONDS * 1000:
        break
    t0 = time.ticks_us()
    plugin.update()
    took = time.ticks_diff(time.ticks_us(), t0)
    kind = "idle" if plugin.event is None else str(plugin.event).split()[2]
    (idle if kind == "idle" else busy).append(took)
    worst.append((took, now, kind))
    if len(worst) > 12:
        worst.sort()
        worst.pop(0)
    if k < len(SHOTS) and now >= SHOTS[k]:
        shots[k][:] = memoryview(screen)
        k += 1
    time.sleep_ms(4)  # the firmware's own work between frames, roughly


def report(label, xs):
    if not xs:
        return
    xs.sort()
    print("%-6s mean %5.1f ms, 95%% %5.1f, worst %5.1f over %d frames" % (
        label, sum(xs) / len(xs) / 1000, xs[len(xs) * 95 // 100] / 1000, xs[-1] / 1000, len(xs)))


report("all", idle + busy)
report("idle", idle)
report("icing", busy)
worst.sort()
print("worst:", ", ".join("%.1f@%d %s" % (w_[0] / 1000, w_[1], w_[2]) for w_ in reversed(worst)))
f = plugin.K.feed
print("feed:", None if f is None else ((f.hex is not None), f.name, f.serial), "face:", plugin.face_text, "demo minute", plugin.demo_m)
for i, ms in enumerate(SHOTS[:k]):
    with open("/remote/cap/out/f%05d.raw" % ms, "wb") as fh:
        fh.write(shots[i])
gc.collect()
print("free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
