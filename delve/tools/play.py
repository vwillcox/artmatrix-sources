"""Runs Delve through update() on this computer, saving frames to previews/ and a contact
sheet. PC only.

    uv run --with pillow --with numpy python tools/play.py seconds [every] [seed] [skip] [key=value ...] [deaths]

seconds: how long to watch; every: seconds between frames saved; seed: the random seed;
skip: seconds to run first without saving. level=N starts at cave N. settings go as key=value (skill=expert,
size=large, dark=always, pace=fast). with "deaths", it keeps the last two seconds of
frames and saves a sheet each time the digger dies.
"""
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

args = [a for a in sys.argv[1:] if "=" not in a and a != "deaths"]
for a in sys.argv[1:]:
    if "=" in a:
        k, v = a.split("=", 1)
        mock.SETTINGS[k] = v
seconds = float(args[0]) if args else 10
every = float(args[1]) if len(args) > 1 else 0.5
random.seed(int(args[2]) if len(args) > 2 else 1)
skip = float(args[3]) if len(args) > 3 else 0.0
watch = "deaths" in sys.argv
name = mock.SETTINGS.pop("name", "play")
start = int(mock.SETTINGS.pop("level", 1))  # the cave to start from

plugin = __import__(str(ROOT / "delve"))
plugin.SAVE = str(ROOT / "previews" / "play_games.json")  # not beside the plugin
out = ROOT / "previews"
out.mkdir(exist_ok=True)
for old in out.glob(name + "_[0-9]*.png"):
    old.unlink()
from PIL import Image  # noqa: E402

FRAME = 33
shots = []
t = 0.0
next_shot = skip
recent = []
seen = 0
worst = 0.0
t0 = time.perf_counter()
while t < seconds + skip:
    mock.clock["ms"] += FRAME
    t += FRAME / 1000
    a = time.perf_counter()
    plugin.update()
    if start > 1 and plugin.game is not None and plugin.game.level == 1:
        plugin.game.level = start  # that cave is made instead
        plugin.game.fx = []
        plugin.game.prepare(start, 0)
        if plugin.game.s is not None:
            plugin.game.start()
    worst = max(worst, time.perf_counter() - a)
    g = plugin.game
    if watch:
        recent.append(Image.fromarray(mock.builtins.screen.arr[..., :3].copy()))
        del recent[:-60]
        died = sum(g.deaths.values()) if g is not None else 0
        if g is not None and died > seen:
            seen = died
            for _ in range(10):  # and a little after
                mock.clock["ms"] += FRAME
                plugin.update()
                recent.append(Image.fromarray(mock.builtins.screen.arr[..., :3].copy()))
            pick = recent[::3]
            sheet = Image.new("RGB", (8 * 260, ((len(pick) + 7) // 8) * 260), (30, 30, 30))
            for i, im in enumerate(pick):
                sheet.paste(im.resize((256, 256), Image.NEAREST), ((i % 8) * 260, (i // 8) * 260))
            path = out / ("death_%d.png" % seen)
            sheet.save(path)
            print("death", seen, g.s.cause, "cave", g.level, "at %.1f s" % t, "->", path)
            if seen >= 4:
                break
        continue
    if t >= next_shot:
        path = out / ("%s_%03d.png" % (name, len(shots)))
        mock.save(str(path))
        shots.append(path)
        next_shot += every
g = plugin.game
print("cave %d, cleared %d, lives %d, deaths %s, worst frame on this computer %.1f ms, %.1f s" % (
    g.level, g.cleared, g.lives, g.deaths, worst * 1000, time.perf_counter() - t0))
if watch or not shots:
    sys.exit(0)
ims = [Image.open(p) for p in shots]
cols = 8
rows = (len(ims) + cols - 1) // cols
size = ims[0].size[0] // 2
sheet = Image.new("RGB", (cols * (size + 4), rows * (size + 4)), (30, 30, 30))
for i, im in enumerate(ims):
    sheet.paste(im.resize((size, size)), ((i % cols) * (size + 4), (i // cols) * (size + 4)))
sheet.save(out / (name + "_sheet.png"))
print("sheet", out / (name + "_sheet.png"))
