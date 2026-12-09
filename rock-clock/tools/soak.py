"""Runs Rock Clock for hours of clock time on this computer with drawing switched off, and
checks the time it shows: 2.5 seconds after every minute the digits must match the clock,
and stand still. Also counts ship deaths and minutes the ship missed. PC only.

    uv run --with pillow --with numpy python tools/soak.py [hours] [start HH:MM] [seed] [key=value ...]
"""
import builtins
import calendar
import random
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

for name in ("clear", "rectangle", "put", "line", "circle", "blit"):
    setattr(mock.Picture, name, lambda self, *a: None)
builtins.screen = mock.Picture(128, 128)

args = [a for a in sys.argv[1:] if "=" not in a]
for a in sys.argv[1:]:
    if "=" in a:
        k, v = a.split("=", 1)
        mock.SETTINGS[k] = v
hours = float(args[0]) if args else 3
hh, mm = (int(x) for x in (args[1] if len(args) > 1 else "22:50").split(":"))
random.seed(int(args[2]) if len(args) > 2 else 1)
mock.EPOCH["s"] = calendar.timegm((2026, 11, 23, hh, mm, 0, 0, 0, 0))

plugin = __import__(str(ROOT / "rock_clock"))
stubbed = False
wrong = 0
checked = 0
minutes_seen = 0
t0 = time.time()
most = {"rocks": 0, "shots": 0, "pieces": 0, "sparks": 0}
frames = int(hours * 3600 * 30)
try:
    for i in range(frames):
        mock.clock["ms"] += 33 if i % 7 else 34
        if i % 54000 == 27000:
            mock.clock["ms"] += 45000  # off screen for a while now and then
        if not stubbed and plugin.parts.get("vec") is not None:
            v = plugin.parts["vec"]
            for name in ("line", "ring", "fade", "lines"):
                setattr(v, name, lambda *a: None)
            stubbed = True
        plugin.update()
        w = plugin.world
        if w is None:
            continue
        local = mock._time.time()
        sec_ms = mock.clock["ms"] % 60000
        if 2500 <= sec_ms < 2533:
            checked += 1
            want = plugin.digits(local)
            f = plugin.face
            if f.text() != want or any(f.loose):
                wrong += 1
                print("WRONG at %s: shows %s, loose %s" % (want, f.text(), [len(x) for x in f.loose]))
        most["rocks"] = max(most["rocks"], len(w.rocks))
        most["shots"] = max(most["shots"], len(w.shots))
        most["pieces"] = max(most["pieces"], sum(len(x) for x in plugin.face.loose) + len(plugin.face.dust))
        most["sparks"] = max(most["sparks"], plugin.art.sparks[0])
except Exception:
    print("FAILED at frame", i)
    traceback.print_exc()
w = plugin.world
print("%.1f hours: minutes checked %d, wrong %d | ship deaths %d (%.1f an hour) %s, jumps %d, missed minutes %d | most %s" % (
    hours, checked, wrong, w.deaths, w.deaths / hours, w.why, w.jumps, w.forced, most))
for (ms, why) in w.log[:8]:
    t = time.gmtime(mock.EPOCH["s"] + ms // 1000)
    print("  death %02d:%02d:%02d %s" % (t[3], t[4], t[5], why))
