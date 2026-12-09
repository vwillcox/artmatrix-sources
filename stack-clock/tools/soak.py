"""Runs Stack Clock for hours of clock time on this computer with drawing switched off and
checks the time it shows: 4.5 seconds after every minute the digits must match the clock
and be fully built. Counts well top-outs and minutes changed without the bar. PC only.

    uv run --with pillow --with numpy python tools/soak.py [hours] [start HH:MM] [seed] [key=value ...]
"""
import builtins
import calendar
import random
import sys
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

plugin = __import__(str(ROOT / "stack_clock"))
stubbed = False
wrong = 0
checked = 0
most = {"well height": 0, "flying": 0, "sparks": 0}
try:
    for i in range(int(hours * 3600 * 30)):
        mock.clock["ms"] += 33 if i % 7 else 34
        if i % 54000 == 27000:
            mock.clock["ms"] += 45000  # off screen for a while now and then
        if not stubbed and plugin.parts.get("vec") is not None:
            v = plugin.parts["vec"]
            for name in ("line", "fade", "blocks", "clear"):
                setattr(v, name, lambda *a: None)
            stubbed = True
        plugin.update()
        if plugin.art is None:
            continue
        local = mock._time.time()
        sec_ms = mock.clock["ms"] % 60000
        if 4500 <= sec_ms < 4533:
            checked += 1
            want = plugin.digits(local)
            f = plugin.face
            if f.text() != want or f.busy():
                wrong += 1
                print("WRONG at %s: shows %s, busy %s" % (want, f.text(), f.busy()))
        w = plugin.well
        most["well height"] = max(most["well height"], max(w.heights()))
        most["flying"] = max(most["flying"], len(plugin.face.flying))
        most["sparks"] = max(most["sparks"], plugin.art.sparks[0])
except Exception:
    print("FAILED at frame", i)
    traceback.print_exc()
w = plugin.well
print("%.1f hours: minutes checked %d, wrong %d | lines %d, top-outs %d, minutes without the bar %d | most %s" % (
    hours, checked, wrong, w.lines, w.tops, plugin.missed, most))
