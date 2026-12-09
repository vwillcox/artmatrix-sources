"""Renders the sun setting ("local") through a day at a few places, on this computer through
tools/mock.py, and puts the frames in a contact sheet with the times in its margins.

    uv run --python pypy@3.11 --with pillow python tools/sun_preview.py previews/sun.png
    uv run --python pypy@3.11 --with pillow python tools/sun_preview.py OUT.png --sunset DIR

Each row is one scene through one day: the midday setting first, for comparison, then an
hour before sunrise, sunrise, mid-morning, noon, the golden hour (the sun 6 degrees up in
the evening), sunset, half an hour after and midnight. Times come from the plugin's own
sun.solar(), and are forced with sun.FORCE as a test on the board would; the labels give
local solar time and the sun's elevation.

--sunset DIR also saves frames 2 minutes apart through one sunset (each let settle), and
every frame of one 2-minute step, for checking that nothing jumps.
"""
import argparse
import calendar
import os
import random
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock  # noqa: E402
from PIL import Image, ImageDraw  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--seed", type=int, default=3)
ap.add_argument("--scale", type=int, default=2)
ap.add_argument("--sunset", default=None)
ap.add_argument("--rows", default="london-jun,london-dec,sydney-dec")
ap.add_argument("--same", action="store_true", help="one scene for every row")
args = ap.parse_args()

PLACES = {
    "london-jun": ("London, 21 June", 51.5, -0.1, (2026, 6, 21)),
    "london-dec": ("London, 21 December", 51.5, -0.1, (2026, 12, 21)),
    "sydney-dec": ("Sydney, 21 December", -33.87, 151.21, (2026, 12, 21)),
    "tromso-jun": ("Tromso, 21 June", 69.65, 18.96, (2026, 6, 21)),
    "tromso-dec": ("Tromso, 21 December", 69.65, 18.96, (2026, 12, 21)),
    "quito-mar": ("Quito, 20 March", -0.18, -78.47, (2026, 3, 20)),
}

# the plugin goes in a folder named the way the board names it (no dots on the way: the
# path is imported as a module name)
root = os.path.join(tempfile.mkdtemp(prefix="seaside_sun_"), "lib", "plugins")
os.makedirs(root, exist_ok=True)
target = os.path.join(root, "seaside")
if os.path.lexists(target):
    os.remove(target) if os.path.islink(target) else shutil.rmtree(target)
os.symlink(os.path.abspath(os.path.join(HERE, "..", "seaside")), target)
random.seed(args.seed)
plugin = __import__(target)
sun = __import__(target + "/sun")


def frame():
    return Image.frombytes("RGB", (128, 128), mock.frame_bytes())


def run(seconds):
    end = mock.clock["ms"] + seconds * 1000
    while mock.clock["ms"] < end:
        mock.clock["ms"] += 33
        plugin.update()


def settle():
    # until any fade and relight are over, then a little more
    for _ in range(600):
        if plugin.cur is not None and not plugin.dark and plugin.fade == 0 and plugin.rgen is None:
            break
        run(0.033)
    run(1.5)


def moments(lat, lng, date):
    # utc seconds of the day's moments at lat, lng, from the plugin's own sums, over the
    # local day: solar midnight to solar midnight
    t0 = calendar.timegm(date + (12, 0, 0, 0, 0, 0)) - int(lng / 15 * 3600)
    ts = [t0 - 12 * 3600 + k * 60 for k in range(24 * 60 + 1)]
    es = [sun.solar(t, lat, lng)[0] for t in ts]
    noon = ts[max(range(len(es)), key=lambda k: es[k])]

    def cross(level, rising):
        for k in range(1, len(es)):
            if rising and es[k - 1] < level <= es[k] and ts[k] <= noon:
                return ts[k]
            if not rising and es[k - 1] >= level > es[k] and ts[k] >= noon:
                return ts[k]
        return None

    rise = cross(-0.833, True)
    set_ = cross(-0.833, False)
    return [
        ("1 h before sunrise", rise - 3600 if rise else None),
        ("sunrise", rise),
        ("mid-morning", (rise + noon) // 2 if rise else noon - 3 * 3600),
        ("noon", noon),
        ("golden hour", cross(6.0, False)),
        ("sunset", set_),
        ("30 min after", set_ + 1800 if set_ else None),
        ("midnight", noon + 12 * 3600),
    ]


def hhmm(t, lng):
    # local mean solar time, near enough for a label
    g = time.gmtime(t + int(lng / 15 * 3600))
    return "%02d:%02d" % (g[3], g[4])


rows = []
plugin.cfg["sun"] = "midday"
run(6)
for r, name in enumerate(args.rows.split(",")):
    label, lat, lng, date = PLACES[name]
    plugin.cfg["sun"] = "midday"
    sun.FORCE = None
    if r and not args.same:
        # a new scene for each place: off screen for 3 s, as when it comes round again
        mock.clock["ms"] += 3000
        run(0.5)
    settle()
    cells = [("midday setting", frame())]
    plugin.cfg["sun"] = "local"
    for what, t in moments(lat, lng, date):
        if t is None:
            cells.append((what + ": none", None))
            continue
        sun.FORCE = (t, lat, lng)
        run(0.1)
        settle()
        e = sun.solar(t, lat, lng)[0]
        cells.append(("%s %s %+.1f" % (what, hhmm(t, lng), e), frame()))
        print(label, cells[-1][0])
    rows.append((label, cells))

s = args.scale
cell = 128 * s
gap = 6
top = 14
sheet = Image.new("RGB", (gap + len(rows[0][1]) * (cell + gap), len(rows) * (cell + 2 * top + gap) + gap),
                  (24, 24, 24))
d = ImageDraw.Draw(sheet)
for r, (label, cells) in enumerate(rows):
    y = gap + r * (cell + 2 * top + gap)
    d.text((gap, y), label, fill=(240, 240, 240))
    for c, (what, im) in enumerate(cells):
        x = gap + c * (cell + gap)
        d.text((x, y + top), what, fill=(200, 200, 200))
        if im is not None:
            sheet.paste(im.resize((cell, cell), Image.NEAREST), (x, y + 2 * top))
sheet.save(args.out)
print(args.out, sheet.size)

if args.sunset:
    # one scene through a London summer sunset, 2 minutes a step
    os.makedirs(args.sunset, exist_ok=True)
    for f in os.listdir(args.sunset):
        if f.endswith(".png"):
            os.remove(os.path.join(args.sunset, f))
    lat, lng = 51.5, -0.1
    set_ = [t for what, t in moments(lat, lng, (2026, 6, 21)) if what == "sunset"][0]
    for k in range(-5, 6):
        t = set_ + k * 120
        sun.FORCE = (t, lat, lng)
        if k == 1:
            # every frame while this step's relight runs
            for n in range(60):
                mock.clock["ms"] += 33
                plugin.update()
                frame().save(os.path.join(args.sunset, "step_%03d.png" % n))
        run(0.1)
        settle()
        frame().save(os.path.join(args.sunset, "sunset_%+03d.png" % (k * 2)))
    print("sunset frames in", args.sunset)
