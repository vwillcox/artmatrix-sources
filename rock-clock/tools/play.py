"""Runs Rock Clock through update() on this computer from a chosen time of day, saving
frames to previews/ and a contact sheet. PC only.

    uv run --with pillow --with numpy python tools/play.py HH:MM:SS seconds [every] [seed] [key=value ...]

e.g. tools/play.py 13:59:40 30 0.5     (the saucer, the hour turning)
     tools/play.py 09:41:53 10 0.25 1 hours=12 look=white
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

plugin = __import__(str(ROOT / "rock_clock"))
out = ROOT / "previews"
out.mkdir(exist_ok=True)
for old in out.glob("play_[0-9]*.png"):
    old.unlink()
shots = []
t = 0.0
next_shot = 0.0
watch = mock.SETTINGS.pop("deaths", None) is not None or "deaths" in sys.argv
recent = []  # with deaths: the last 2.4 seconds of frames, saved when the ship is hit
seen = 0
while t < seconds:
    mock.clock["ms"] += 33
    t += 0.033
    plugin.update()
    if watch:
        from PIL import Image  # noqa: E402
        recent.append(Image.fromarray(mock.builtins.screen.arr[..., :3].copy()))
        del recent[:-72]
        w = plugin.world
        if w is not None and w.deaths > seen:
            seen = w.deaths
            for _ in range(6):  # and a little after
                mock.clock["ms"] += 33
                plugin.update()
                recent.append(Image.fromarray(mock.builtins.screen.arr[..., :3].copy()))
            pick = recent[::3]
            sheet = Image.new("RGB", (8 * 260, ((len(pick) + 7) // 8) * 260), (30, 30, 30))
            for i, im in enumerate(pick):
                sheet.paste(im.resize((256, 256), Image.NEAREST), ((i % 8) * 260, (i // 8) * 260))
            sheet.save(out / ("death_%d.png" % seen))
            print("death", seen, w.log[-1][1], "at", "%.1f s" % t, "->", out / ("death_%d.png" % seen))
            if seen >= 3:
                break
        continue
    if t >= next_shot:
        path = out / ("play_%03d.png" % len(shots))
        mock.save(str(path))
        shots.append(path)
        next_shot += every
w = plugin.world
print("deaths %d, forced %d, rocks %d, shown %s" % (w.deaths, w.forced, len(w.rocks), plugin.face.text()))

if watch:
    sys.exit(0)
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
