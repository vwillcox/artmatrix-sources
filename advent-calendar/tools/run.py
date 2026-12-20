"""Runs the Advent Calendar on this computer through tools/mock.py, the way the board would,
and saves frames as PNGs, with the card's files read from sd/ (or none, to test without).

    uv run --with pillow python tools/run.py OUT [options]

    --date D         the board's clock (UTC) starts here, e.g. 2026-12-13T09:00
    --seconds S      how long it's on screen each visit (default 10)
    --visits N       visits, with 20 s off screen between (default 1)
    --at T,T,...     save frames at these times into each visit, in seconds
    --settings J     settings as JSON, e.g. '{"films": "tour", "cheerlights": "on"}'
    --delay S        the firmware's turn length, config.delay (default 10)
    --nocard         run as if there were no SD card
    --sheet FILE     the saved frames side by side, 2x size
"""
import sys

sys.dont_write_bytecode = True
import argparse
import calendar
import json
import os
import shutil
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock  # noqa: E402
from PIL import Image  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--date", default="2026-12-13T09:00")
ap.add_argument("--seconds", type=float, default=10)
ap.add_argument("--visits", type=int, default=1)
ap.add_argument("--at", default="")
ap.add_argument("--settings", default="{}")
ap.add_argument("--delay", type=int, default=10)
ap.add_argument("--nocard", action="store_true")
ap.add_argument("--sheet", default=None)
args = ap.parse_args()

mock.set_clock(calendar.timegm(time.strptime(args.date, "%Y-%m-%dT%H:%M")))
mock.cfgmod.delay = args.delay
mock.SETTINGS.update(json.loads(args.settings))
mock.SD_ROOT = None if args.nocard else os.path.join(HERE, "..", "sd")

os.makedirs(args.out, exist_ok=True)
for f in os.listdir(args.out):
    if f.endswith(".png"):
        os.remove(os.path.join(args.out, f))

src = os.path.join(HERE, "..", "advent_calendar")
root = os.path.join(os.path.abspath(args.out), "mocklib", "lib", "plugins")
os.makedirs(root, exist_ok=True)
target = os.path.join(root, "advent_calendar")
if os.path.lexists(target):
    os.remove(target) if os.path.islink(target) else shutil.rmtree(target)
os.symlink(os.path.abspath(src), target)
plugin = __import__(target)

shots = [float(t) for t in args.at.split(",") if t]
saved = []
host_ms = []
phases = []
for v in range(args.visits):
    start = mock.clock["ms"]
    todo = list(shots)
    while mock.clock["ms"] - start < args.seconds * 1000:
        t0 = time.perf_counter()
        plugin.update()
        host_ms.append((time.perf_counter() - t0) * 1000)
        t = (mock.clock["ms"] - start) / 1000
        if not phases or phases[-1][1] != plugin.phase:
            phases.append((round(t, 2), plugin.phase))
        while todo and t >= todo[0]:
            name = os.path.join(args.out, "v%d_%05.2fs.png" % (v, todo.pop(0)))
            mock.frame_rgb().save(name)
            saved.append(name)
        mock.clock["ms"] += 20
    print("visit %d phases (s, phase):" % v, phases)
    phases = []
    mock.clock["ms"] += 20000

print("saved %d frames; host ms a frame mean %.1f worst %.1f" % (len(saved), sum(host_ms) / len(host_ms), max(host_ms)))
if args.sheet and saved:
    ims = [Image.open(p) for p in saved]
    cols = min(len(ims), 6)
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 132 - 4, rows * 132 - 4), (40, 40, 40))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * 132, (i // cols) * 132))
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(args.sheet)
