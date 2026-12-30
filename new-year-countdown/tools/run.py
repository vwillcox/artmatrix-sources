"""Runs New Year Countdown on this computer through tools/mock.py and saves frames.

    uv run --python pypy@3.11 --with pillow python tools/run.py OUT [options]

    --date D         the board's clock (UTC) at the start, e.g. 2026-12-31T23:59:25
    --seconds S      how long to run
    --at T,T,...     save frames at these times, in seconds
    --history C,C    colours before it starts, oldest first
    --change T:C,..  colours set while it runs
    --settings J     settings as JSON, e.g. '{"demo": "on"}'
    --zone Z         the board's time zone key (default uk)
    --sheet FILE     the saved frames in rows of 6, 3x size
    --gif FILE       every third frame as a GIF, 3x size
"""
import sys

sys.dont_write_bytecode = True
import argparse
import calendar
import json
import os
import random
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock  # noqa: E402
from PIL import Image  # noqa: E402

HEX = {"red": "#FF0000", "green": "#008000", "blue": "#0000FF", "cyan": "#00FFFF", "white": "#FFFFFF",
       "oldlace": "#FDF5E6", "purple": "#800080", "magenta": "#FF00FF", "yellow": "#FFFF00",
       "orange": "#FFA500", "pink": "#FFC0CB"}
ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--date", default="2026-12-31T23:59:25")
ap.add_argument("--seconds", type=float, default=60)
ap.add_argument("--at", default="1")
ap.add_argument("--history", default="red,green,blue,purple,orange,cyan,white,magenta,yellow,pink,green,blue")
ap.add_argument("--change", default="")
ap.add_argument("--settings", default="{}")
ap.add_argument("--zone", default="uk")
ap.add_argument("--sheet")
ap.add_argument("--gif")
args = ap.parse_args()

mock.set_clock(calendar.timegm(time.strptime(args.date, "%Y-%m-%dT%H:%M:%S")))
mock.SETTINGS.update(json.loads(args.settings))
sys.modules["config"] = type(sys)("config")
sys.modules["config"].time_zone = args.zone
random.seed(1)
for n, name in enumerate(c for c in args.history.split(",") if c):
    mock.SCRIPT.append((-100000 + n, name, HEX[name]))
for item in (c for c in args.change.split(",") if c):
    at, name = item.split(":")
    mock.SCRIPT.append((int(float(at) * 1000), name, HEX[name]))

os.makedirs(args.out, exist_ok=True)
root = os.path.join(os.path.abspath(args.out), "lib", "plugins")
shutil.rmtree(root, ignore_errors=True)
os.makedirs(root)
target = os.path.join(root, "new_year_countdown")
os.symlink(os.path.abspath(os.path.join(HERE, "..", "new_year_countdown")), target)
# stands in for the firmware's main program, to see the turn held
main = sys.modules["__main__"]
main.last_changed = 0
main.start_transition = None
plugin = __import__(target)

shots = sorted(float(t) for t in args.at.split(","))
saved, movie, held, n = [], [], [], 0
while mock.clock["ms"] < args.seconds * 1000 + 34:
    main.last_changed = 0
    plugin.update()
    if main.last_changed:
        held.append(mock.clock["ms"])
    im = None
    if (shots and mock.clock["ms"] >= shots[0] * 1000) or (args.gif and n % 3 == 0):
        im = Image.frombytes("RGB", (128, 128), mock.frame_bytes())
    if args.gif and n % 3 == 0:
        movie.append(im.resize((384, 384), Image.NEAREST).quantize(64, dither=Image.Dither.NONE))
    while shots and mock.clock["ms"] >= shots[0] * 1000:
        name = os.path.join(args.out, "%06.1f.png" % shots.pop(0))
        im.save(name)
        saved.append(im)
    n += 1
    mock.clock["ms"] += 33
print("%d frames run, %d saved; turn held %s; reads %s" % (
    n, len(saved), "%.1f-%.1f s" % (held[0] / 1000, held[-1] / 1000) if held else "never",
    [r[0] for r in mock.FETCH_LOG]))
if args.sheet and saved:
    rows = -(-len(saved) // 6)
    sheet = Image.new("RGB", (min(6, len(saved)) * 132 - 4, rows * 132 - 4), (60, 60, 60))
    for i, im in enumerate(saved):
        sheet.paste(im, (i % 6 * 132, i // 6 * 132))
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(args.sheet)
if args.gif:
    movie[0].save(args.gif, save_all=True, append_images=movie[1:], duration=99, loop=0)
