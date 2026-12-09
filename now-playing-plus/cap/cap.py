# Runs the plugin from this computer and keeps screenshots, written here at the end.
# Nothing is written to the board's storage. cap/plan.json lists the runs: the
# settings for each, the clock to start it at, how long, and when to take each shot
# (seconds on the plugin's own clock).
import sys
import time
import gc
import json

sys.path.append("/")
plan = json.loads(open("/remote/cap/plan.json").read())

import plugin_config as pc
_real = pc.plugin_config
forced = {}


def patched(name, defaults):
    if name == "now_playing_plus":
        out = dict(defaults)
        out.update(forced)
        return out
    return _real(name, defaults)


pc.plugin_config = patched
NAME = "/remote/now_playing_plus"
only = plan.get("only")

for run in plan["runs"]:
    if only and run["name"] not in only:
        continue
    forced.clear()
    forced.update(run["settings"])
    sys.modules.pop(NAME, None)
    gc.collect()
    free0 = gc.mem_free()
    t = time.ticks_ms()
    m = __import__(NAME)
    print("==", run["name"], "import ms", time.ticks_diff(time.ticks_ms(), t), "heap", free0 - gc.mem_free())
    m.clock_ms = int(run.get("start", 0) * 1000)
    shots = run["shots"]
    kept = [bytearray(128 * 128 * 4) for _ in shots]
    taken = n = slow = worst = total = 0
    start = time.ticks_ms()
    try:
        while time.ticks_diff(time.ticks_ms(), start) < run["seconds"] * 1000:
            a = time.ticks_us()
            m.update()
            spent = time.ticks_diff(time.ticks_us(), a)
            n += 1
            total += spent
            if spent > worst:
                worst = spent
                worst_at = m.clock
            if spent > 40000:
                slow += 1
            while taken < len(shots) and m.clock >= shots[taken]:
                kept[taken][:] = memoryview(screen)
                fr = m.frame
                print("shot %d clock %.2f card %.2f since %.2f paused %s scene %s heard %s nothing %s connected %s playing %s" % (taken, m.clock, getattr(fr, "card", -1), getattr(fr, "since", -1), getattr(fr, "paused", None), m.last_scene, m.heard, m.nothing, m.connected, m.playing))
                taken += 1
    except Exception as e:
        sys.print_exception(e)
    print("frames", n, "mean ms %.1f" % (total / max(n, 1) / 1000), "worst ms %.1f at %.1f" % (worst / 1000, worst_at if n else 0), "over 40 ms", slow)
    for i in range(taken):
        with open("/remote/cap/out/%s%02d.raw" % (run["name"], i), "wb") as f:
            f.write(kept[i])
    print("saved", taken)
    kept = None
    gc.collect()
