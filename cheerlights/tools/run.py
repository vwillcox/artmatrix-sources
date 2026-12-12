"""Runs CheerLights Scenes on this computer through tools/mock.py, the way the board would,
and saves frames as PNGs.

    uv run --python pypy@3.11 --with pillow python tools/run.py OUT [options]

    --theme NAME     snow, lights, bulbs, tree, globe, street, fire, fireworks, lava, glow,
                     earth, disco or tour; or one being made (see WIP in __init__.py)
    --seconds S      how long to run (default 6)
    --at T,T,...     save frames at these times, in seconds (default: the end)
    --history C,C    the colours before it starts, oldest first (default a mixed set)
    --change T:C,..  colours set while it runs, at T seconds (e.g. 4:blue,9:orange)
    --settings J     other settings as JSON, e.g. '{"name": "always"}'
    --seed N         random seed (default 1)
    --profile        host ms a frame (mean, worst); only relative to the board's
    --sheet FILE     also put the saved frames side by side in one picture, 3x size
    --date D         the board's clock starts at this UTC time, e.g. 2026-12-24T18:00
                     (default: this computer's)
"""
import sys

sys.dont_write_bytecode = True  # nothing in the plugin folder but the plugin
import argparse
import json
import os
import random
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock  # noqa: E402
from PIL import Image  # noqa: E402

HEX = {"red": "#FF0000", "green": "#008000", "blue": "#0000FF", "cyan": "#00FFFF", "white": "#FFFFFF",
       "oldlace": "#FDF5E6", "warmwhite": "#FDF5E6", "purple": "#800080", "magenta": "#FF00FF",
       "yellow": "#FFFF00", "orange": "#FFA500", "pink": "#FFC0CB"}

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--theme", default="snow")
ap.add_argument("--seconds", type=float, default=6.0)
ap.add_argument("--at", default=None)
ap.add_argument("--history", default="red,green,blue,purple,orange,green")
ap.add_argument("--change", default="")
ap.add_argument("--settings", default="{}")
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--profile", action="store_true")
ap.add_argument("--sheet", default=None)
ap.add_argument("--date", default=None)
args = ap.parse_args()

if args.date:
    import calendar
    epoch = calendar.timegm(time.strptime(args.date, "%Y-%m-%dT%H:%M"))
    mock.set_clock(epoch)
settings = {"theme": args.theme}
settings.update(json.loads(args.settings))
mock.SETTINGS.update(settings)
random.seed(args.seed)
for n, name in enumerate(c for c in args.history.split(",") if c):
    mock.SCRIPT.append((-100000 + n, name, HEX.get(name, name)))
for item in (c for c in args.change.split(",") if c):
    at, name = item.split(":")
    mock.SCRIPT.append((int(float(at) * 1000), name, HEX.get(name, name)))
mock.SCRIPT.sort()

os.makedirs(args.out, exist_ok=True)
for f in os.listdir(args.out):
    if f.endswith(".png"):
        os.remove(os.path.join(args.out, f))

# the plugin goes in a folder named the way the board names it
src = os.path.join(HERE, "..", "cheerlights")
root = os.path.join(os.path.abspath(args.out), "mocklib", "lib", "plugins")
os.makedirs(root, exist_ok=True)
target = os.path.join(root, "cheerlights")
if os.path.lexists(target):
    os.remove(target) if os.path.islink(target) else shutil.rmtree(target)
os.symlink(os.path.abspath(src), target)
plugin = __import__(target)

shots = sorted(float(t) for t in args.at.split(",")) if args.at else [args.seconds]
frame_ms = []
saved = []
mock.clock["ms"] = 0
while mock.clock["ms"] < args.seconds * 1000 + 34:
    t0 = time.perf_counter()
    plugin.update()
    frame_ms.append((time.perf_counter() - t0) * 1000)
    while shots and mock.clock["ms"] >= shots[0] * 1000:
        name = os.path.join(args.out, "%s_%05.1fs.png" % (args.theme, shots.pop(0)))
        Image.frombytes("RGB", (128, 128), mock.frame_bytes()).save(name)
        saved.append(name)
    mock.clock["ms"] += 33

print("saved %d frames to %s" % (len(saved), args.out))
if args.profile and len(frame_ms) > 10:
    xs = frame_ms[5:]
    print("update() host ms over %d frames: mean %.2f, worst %.2f" % (len(xs), sum(xs) / len(xs), max(xs)))
if args.sheet and saved:
    ims = [Image.open(p) for p in saved]
    sheet = Image.new("RGB", (len(ims) * 132 - 4, 128))
    for i, im in enumerate(ims):
        sheet.paste(im, (i * 132, 0))
    sheet.resize((sheet.width * 3, sheet.height * 3), Image.NEAREST).save(args.sheet)
