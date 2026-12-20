# Runs the Advent Calendar on the board from this computer (mpremote mount), from
# build/advent_calendar (the .mpy files the board would run), reading the real SD card.
# Several visits of VISIT seconds with a gap between, as the firmware's turns do. Prints frame
# times by phase (mean, 95%, worst) and saves a few frames to cap/out/*.raw. Nothing is
# written to the board or the card. Start it with cap/run.sh plugin.py.
# cap/settings.json, if there is one, sets the plugin's settings (as the settings page would).
import gc
import json
import os
import sys
import time

VISIT = 10
VISITS = 3
SHOTS = (0.8, 2.0, 2.9, 3.6, 5.0, 9.3)  # seconds into the first visit

os.chdir("/")
sys.path.append("/")
exec(open("/remote/tools/sdmount.py").read())
print("sd:", "sd" in os.listdir("/"), sorted(os.listdir("/sd/advent_calendar")))

PREFIX = ""
try:
    DAY  # noqa: B018  set by cap/run.sh: DAY=7 pretends it's 7 December, for one visit
except NameError:
    DAY = 0
try:
    CHEER  # noqa: B018  CHEER=1 cap/run.sh: with the CheerLights colour
except NameError:
    CHEER = 0
try:
    with open("/remote/cap/settings.json") as fh:
        forced = json.load(fh)
except OSError:
    forced = {}
if DAY:
    forced = {"test": "on", "pretend": "2026-12-%02dT09:00" % DAY}
    VISITS = 1
    PREFIX = "day%02d_" % DAY
    if CHEER:
        forced["cheerlights"] = "on"
import plugin_config  # noqa: E402

_real = plugin_config.plugin_config


def _forced(name, defaults):
    out = dict(_real(name, defaults))
    out.update(forced)
    return out


plugin_config.plugin_config = _forced
import config  # noqa: E402

print("settings:", forced, "turn", config.delay, "s")

if forced.get("cheerlights") == "on":
    # the colour is fetched over Wi-Fi, which main.py would have joined
    import network  # noqa: E402

    if not network.WLAN(network.STA_IF).isconnected():
        import wifi  # noqa: E402  the firmware's own, which reads config.py

        wifi.connect(timeout=20)
    print("wifi:", network.WLAN(network.STA_IF).isconnected())
frames = [bytearray(65536) for _ in SHOTS]
gc.collect()
free0 = gc.mem_free()
t = time.ticks_ms()
plugin = __import__("/remote/build/advent_calendar")
print("import %d ms, heap used %d kB" % (time.ticks_diff(time.ticks_ms(), t), (free0 - gc.mem_free()) // 1024))
import gc as _gc  # noqa: E402
print("gc threshold", _gc.threshold())
parts = {}  # the slowest call of some drawing parts, in us


def _timing(name):
    fn = getattr(plugin, name)

    def wrapped(*a):
        t0 = time.ticks_us()
        r = fn(*a)
        dt = time.ticks_diff(time.ticks_us(), t0)
        if dt > parts.get(name, (0,))[0]:
            parts[name] = (dt, plugin.phase, time.ticks_diff(time.ticks_ms(), plugin.phase_at))
        return r
    setattr(plugin, name, wrapped)


for _name in ("zoomed", "swing", "grow", "draw_calendar", "decode", "opening", "film_step", "check_season", "start_film"):
    _timing(_name)
NAMES = ("hold", "zoom", "wait", "swing", "grow", "film", "shrink", "unzoom", "number")
times = {}
worst = {}  # phase: (us, ms into the phase) of its slowest frame
alls = []
for v in range(VISITS):
    start = time.ticks_ms()
    shots = list(SHOTS) if v == 0 else []
    seen = []
    while time.ticks_diff(time.ticks_ms(), start) < VISIT * 1000:
        t0 = time.ticks_us()
        plugin.update()
        took = time.ticks_diff(time.ticks_us(), t0)
        ph = plugin.phase
        times.setdefault(ph, []).append(took)
        if took > worst.get(ph, (0, 0))[0]:
            worst[ph] = (took, time.ticks_diff(time.ticks_ms(), plugin.phase_at))
        alls.append(took)
        if not seen or seen[-1][1] != NAMES[ph]:
            seen.append((time.ticks_diff(time.ticks_ms(), start) / 1000, NAMES[ph]))
        el = time.ticks_diff(time.ticks_ms(), start) / 1000
        if shots and el >= shots[0]:
            frames[len(SHOTS) - len(shots)][:] = memoryview(screen)
            shots.pop(0)
        time.sleep_ms(1)  # the firmware's flip and other work take a little each frame
    print("visit", v, " ".join("%.1f %s" % s for s in seen), "| film stalls", plugin.stalls, "read", plugin.S.film_got)
    time.sleep_ms(2500)  # off screen

for ph in sorted(times):
    xs = sorted(times[ph])
    print("%-7s %4d frames: mean %5.1f ms, 95%% %5.1f, worst %5.1f" % (
        NAMES[ph], len(xs), sum(xs) / len(xs) / 1000, xs[len(xs) * 95 // 100] / 1000, xs[-1] / 1000),
        "(at %d ms in)" % worst[ph][1])
xs = sorted(alls)
print("ALL     %4d frames: mean %5.1f ms, 95%% %5.1f, worst %5.1f" % (len(xs), sum(xs) / len(xs) / 1000,
                                                                   xs[len(xs) * 95 // 100] / 1000, xs[-1] / 1000))
for i, s in enumerate(SHOTS):
    with open("/remote/cap/out/%sshot_%04.1f.raw" % (PREFIX, s), "wb") as fh:
        fh.write(frames[i])
print("slowest calls (us, phase, ms in):", parts)
if plugin.FEED is not None:
    print("cheerlights colour:", plugin.FEED.rgb, plugin.FEED.name)
gc.collect()
print("free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
