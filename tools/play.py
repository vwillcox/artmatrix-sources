"""Runs Stack Clock through update() on this computer from a chosen time of day, saving
frames to previews/ and a contact sheet. PC only.

    uv run --with pillow --with numpy python tools/play.py HH:MM:SS seconds [every] [seed] [key=value ...]

e.g. tools/play.py 13:59:50 14 0.4     (the hour turning)
"""
import calendar
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

args = [a for a in sys.argv[1:] if "=" not in a]
for a in sys.argv[1:]:
    if "=" in a:
        k, v = a.split("=", 1)
        mock.SETTINGS[k] = v
hh, mm, ss = (int(x) for x in args[0].split(":"))
seconds = float(args[1]) if len(args) > 1 else 10
every = float(args[2]) if len(args) > 2 else 0.5
random.seed(int(args[3]) if len(args) > 3 else 1)
mock.EPOCH["s"] = calendar.timegm((2026, 11, 23, hh, mm, ss, 0, 0, 0))

plugin = __import__(str(ROOT / "stack_clock"))
out = ROOT / "previews"
out.mkdir(exist_ok=True)
for old in out.glob("play_[0-9]*.png"):
    old.unlink()
shots = []
t = 0.0
next_shot = 0.0
while t < seconds:
    mock.clock["ms"] += 33
    t += 0.033
    plugin.update()
    if t >= next_shot:
        path = out / ("play_%03d.png" % len(shots))
        mock.save(str(path))
        shots.append(path)
        next_shot += every
w = plugin.well
print("shows %s, lines %d, tops %d, missed %d" % (plugin.face.text(), w.lines, w.tops, plugin.missed))

from PIL import Image  # noqa: E402
ims = [Image.open(p) for p in shots]
cols = 8
rows = (len(ims) + cols - 1) // cols
size = ims[0].size[0] // 2
sheet = Image.new("RGB", (cols * (size + 4), rows * (size + 4)), (30, 30, 30))
for i, im in enumerate(ims):
    sheet.paste(im.resize((size, size)), ((i % cols) * (size + 4), (i // cols) * (size + 4)))
sheet.save(out / "play_sheet.png")
print("sheet", out / "play_sheet.png")
