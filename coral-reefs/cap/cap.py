# Runs the plugin from this computer and keeps a few screenshots, written here at
# the end. Nothing is written to the board's storage. The plan (settings, how long,
# when to take each shot) is in cap/plan.json.
import sys
import time
import gc
import json

sys.path.append("/")
plan = json.loads(open("/remote/cap/plan.json").read())

import plugin_config as pc
_real = pc.plugin_config


def forced(name, defaults):
    if name == "coral_reefs":
        out = dict(defaults)
        out.update(plan["settings"])
        return out
    return _real(name, defaults)


pc.plugin_config = forced

gc.collect()
free0 = gc.mem_free()
t = time.ticks_ms()
m = __import__("/remote/coral_reefs")
print("import ms", time.ticks_diff(time.ticks_ms(), t))
gc.collect()
print("heap used by import", free0 - gc.mem_free(), "free", gc.mem_free())

shots = plan["shots"]
kept = [bytearray(128 * 128 * 4) for _ in shots]
start = time.ticks_ms()
n = 0
slow = 0
worst = 0
total = 0
taken = 0
end_ms = int(plan["seconds"] * 1000)
reef_seen = None
try:
    while True:
        now = time.ticks_diff(time.ticks_ms(), start)
        if now > end_ms:
            break
        a = time.ticks_us()
        m.update()
        spent = time.ticks_diff(time.ticks_us(), a)
        if m.current != reef_seen:
            print("at", now, "ms reef", m.current, "readings", len(m.noaa.readings), "frame us", spent)
            reef_seen = m.current
        if now > 3000:
            n += 1
            total += spent
            worst = max(worst, spent)
            if spent > 50000:
                slow += 1
        if taken < len(shots) and now >= shots[taken] * 1000:
            kept[taken][:] = memoryview(screen)
            taken += 1
except Exception as e:
    sys.print_exception(e)

print("frames", n, "mean ms", total / max(n, 1) / 1000, "worst ms", worst / 1000, "over 50 ms", slow)
print("readings", len(m.noaa.readings), m.noaa.readings.get(m.current))
gc.collect()
print("heap free at end", gc.mem_free())
for i in range(taken):
    with open("/remote/cap/out/%s%02d.raw" % (plan.get("name", "shot"), i), "wb") as f:
        f.write(kept[i])
print("saved", taken)
