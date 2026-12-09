"""Renders the moon in the "local" sun setting on this computer, through tools/mock.py, as a
contact sheet with the times in its margins.

    uv run --python pypy@3.11 --with pillow python tools/moon_preview.py previews/moon.png
    uv run --python pypy@3.11 --with pillow python tools/moon_preview.py OUT.png --moonset DIR

Four rows, all London and the one scene: a night when the moon sets in the middle of it, a
night with no moon, a full moon rising at dusk, and the moon by day into the evening. The
nights are found with the plugin's own sums (sun.solar and the moon's) in the months from
--from, and forced with sun.FORCE as a test on the board would; the labels give UTC (London's
winter clock) and the moon's altitude.

--moonset DIR also saves frames 2 minutes apart through the first row's moonset (each let
settle), and every frame of one 2-minute step, and prints how much changes between them.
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
ap.add_argument("--seed", type=int, default=2)
ap.add_argument("--scale", type=int, default=2)
ap.add_argument("--moonset", default=None)
ap.add_argument("--from", dest="start", default="2026-11-01")
args = ap.parse_args()

LAT, LNG = 51.5, -0.1

root = os.path.join(tempfile.mkdtemp(prefix="seaside_moon_"), "lib", "plugins")
os.makedirs(root, exist_ok=True)
target = os.path.join(root, "seaside")
if os.path.lexists(target):
    os.remove(target) if os.path.islink(target) else shutil.rmtree(target)
os.symlink(os.path.abspath(os.path.join(HERE, "..", "seaside")), target)
random.seed(args.seed)
plugin = __import__(target)
sun = __import__(target + "/sun")
moon = sun.moon


def frame():
    return Image.frombytes("RGB", (128, 128), mock.frame_bytes())


def run(seconds):
    end = mock.clock["ms"] + seconds * 1000
    while mock.clock["ms"] < end:
        mock.clock["ms"] += 33
        plugin.update()


def settle():
    for _ in range(600):
        if plugin.cur is not None and not plugin.dark and plugin.fade == 0 and plugin.rgen is None:
            break
        run(0.033)
    run(1.5)


def crossing(f, t0, t1, level, down, step=60):
    # the first time in t0..t1 f(t) crosses level, going down or up
    a = f(t0)
    for t in range(t0 + step, t1 + 1, step):
        b = f(t)
        if (a >= level > b) if down else (a < level <= b):
            return t
        a = b
    return None


def sun_e(t):
    return sun.solar(t, LAT, LNG)[0]


def moon_e(t):
    return moon(t, LAT, LNG)[0]


def nights():
    # each night from --from for three months: (sunset, next sunrise)
    y, m, d = (int(x) for x in args.start.split("-"))
    day0 = calendar.timegm((y, m, d, 12, 0, 0, 0, 0, 0))
    for k in range(92):
        noon = day0 + k * 86400
        s = crossing(sun_e, noon, noon + 12 * 3600, -0.833, True)
        r = crossing(sun_e, noon + 12 * 3600, noon + 24 * 3600, -0.833, False)
        if s and r:
            yield noon, s, r


def find():
    # the four rows' times
    sets = dark = full = day = None
    for noon, s, r in nights():
        frac = moon(noon + 12 * 3600, LAT, LNG)[2]
        if sets is None and 0.35 < frac < 0.65:
            ms = crossing(moon_e, s + 4 * 3600, r - 4 * 3600, -0.83, True)
            if ms:
                sets = [("1 h after sunset", s + 3600), ("moonset -2 h", ms - 7200),
                        ("-40 min", ms - 2400), ("-12 min", ms - 720), ("moonset", ms),
                        ("+12 min", ms + 720), ("+1 h", ms + 3600), ("1 h before sunrise", r - 3600)]
        if dark is None and frac < 0.03:
            m = (s + r) // 2
            dark = [("sunset", s), ("+30 min", s + 1800), ("+1 h", s + 3600), ("+2 h", s + 7200),
                    ("midnight", m), ("+3 h", m + 3 * 3600), ("1 h before sunrise", r - 3600),
                    ("30 min before", r - 1800)]
        if frac > 0.93:
            mr = crossing(moon_e, s - 7200, s + 7200, -0.83, False)
            if mr and abs(mr - s) < 3000 and (full is None or abs(mr - s) < abs(full[2][1] - full[1][1])):
                full = [("1 h before sunset", s - 3600), ("sunset", s), ("moonrise", mr),
                        ("+15 min", mr + 900), ("+40 min", mr + 2400), ("+1.5 h", mr + 5400),
                        ("+4 h", mr + 4 * 3600), ("midnight", (s + r) // 2)]
        if day is None and 0.4 < frac < 0.75 and moon(noon + 3 * 3600, LAT, LNG)[0] > 10:
            day = [("noon", noon), ("+2 h", noon + 7200), ("golden hour", s - 2400),
                   ("sunset", s), ("+30 min", s + 1800), ("+1 h", s + 3600), ("+2 h", s + 7200),
                   ("midnight", (s + r) // 2)]
    return [("London: the moon sets in the night", sets), ("London: no moon", dark),
            ("London: a full moon rising at dusk", full), ("London: the moon by day", day)]


def hhmm(t):
    g = time.gmtime(t)
    return "%d/%d %02d:%02d" % (g[2], g[1], g[3], g[4])


plugin.cfg["sun"] = "midday"
run(6)
settle()
plugin.cfg["sun"] = "local"
rows = []
for label, times in find():
    cells = []
    if times is None:
        print(label, ": none found")
        continue
    for what, t in sorted(times, key=lambda c: c[1]):
        sun.FORCE = (t, LAT, LNG)
        run(0.1)
        settle()
        alt, _, frac, wax = moon(t, LAT, LNG)
        cells.append(("%s %s" % (what, hhmm(t)), "moon %+.0f, %d%%" % (alt, frac * 100), frame()))
        print(label, cells[-1][0], cells[-1][1])
    rows.append((label, cells, times))

s = args.scale
cell = 128 * s
gap = 6
top = 12
sheet = Image.new("RGB", (gap + 8 * (cell + gap), len(rows) * (cell + 3 * top + gap) + gap), (24, 24, 24))
d = ImageDraw.Draw(sheet)
for r, (label, cells, _) in enumerate(rows):
    y = gap + r * (cell + 3 * top + gap)
    d.text((gap, y), label, fill=(240, 240, 240))
    for c, (what, sub, im) in enumerate(cells):
        x = gap + c * (cell + gap)
        d.text((x, y + top), what, fill=(200, 200, 200))
        d.text((x, y + 2 * top), sub, fill=(160, 160, 160))
        sheet.paste(im.resize((cell, cell), Image.NEAREST), (x, y + 3 * top))
sheet.save(args.out)
print(args.out, sheet.size)

if args.moonset and rows:
    # through the first row's moonset, 2 minutes a step
    os.makedirs(args.moonset, exist_ok=True)
    for f in os.listdir(args.moonset):
        if f.endswith(".png"):
            os.remove(os.path.join(args.moonset, f))
    ms = [t for what, t in rows[0][2] if what == "moonset"][0]
    H = plugin.cur.H
    prev = None
    worst = []

    def sea_sand(im):
        # the mean colour of the sea and of the sand: the light on them, less the waves
        b = im.tobytes()
        sea = [sum(b[H * 384 + c:(H + 20) * 384:3]) / 2560 for c in range(3)]
        sand = [sum(b[110 * 384 + c::3]) / (18 * 128) for c in range(3)]
        return sea, sand

    for k in range(-30, 8):
        t = ms + k * 120
        sun.FORCE = (t, LAT, LNG)
        if k == -2:
            # every frame of this step's relight: the static picture between frames
            last = bytes(plugin.cur.bg)
            for n in range(60):
                mock.clock["ms"] += 33
                plugin.update()
                frame().save(os.path.join(args.moonset, "step_%03d.png" % n))
                bg = bytes(plugin.cur.bg)
                worst.append(max(abs(a - b) for a, b in zip(bg[:H * 512], last[:H * 512])))
                last = bg
        run(0.1)
        settle()
        im = frame()
        im.save(os.path.join(args.moonset, "moonset_%+04d.png" % (k * 2)))
        bg = bytes(plugin.cur.bg)
        sea, sand = sea_sand(im)
        if prev is not None:
            d = [abs(a - b) for a, b in zip(bg[:H * 512], prev[:H * 512])]
            big = sum(1 for x in d if x > 12)
            print("%+4d min: moon %+.2f  sky: %3d values change by more than 12, most %3d  "
                  "sea %5.1f %5.1f %5.1f  sand %5.1f %5.1f %5.1f" % (
                      k * 2, moon_e(t), big, max(d), sea[0], sea[1], sea[2], sand[0], sand[1], sand[2]))
        prev = bg
    print("the sky between frames through one step: most change %d" % max(worst))
    print("moonset frames in", args.moonset)
