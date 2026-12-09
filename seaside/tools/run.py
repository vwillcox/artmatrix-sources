"""Runs Seaside on this computer through tools/mock.py, the way the board would, and saves
frames. Based on the artmatrix-plugins mockrun.py, with timing and visits added.

    uv run --python pypy@3.11 --with pillow python tools/run.py OUT [options]

    --seconds S     how long each visit lasts (default 4)
    --start S       save frames from this far into each visit (default: the last frame only)
    --every N       save every Nth frame from --start
    --visits K      come on screen K times, off screen --gap ms between: a new scene each time
    --seed N        random seed (default 1)
    --settings J    settings as JSON, e.g. '{"pace": "calm"}'
    --profile       print host ms per frame (mean, worst) for update() and each kernel, and
                    the pixels each kind of work touched
    --at T          the sun setting at a time, in UTC: 2026-06-21T20:30 (sets "sun": "local"
                    and sun.FORCE, as a test would; not a setting)
    --place LAT,LNG where, with --at (default London, 51.5,-0.1)

PyPy runs the viper kernels as plain Python many times faster than CPython; both work.
Host times are only relative: the board is a different machine (see README).
"""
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

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--seconds", type=float, default=4.0)
ap.add_argument("--start", type=float, default=None)
ap.add_argument("--every", type=int, default=1)
ap.add_argument("--visits", type=int, default=1)
ap.add_argument("--gap", type=int, default=30000)
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--settings", default="{}")
ap.add_argument("--profile", action="store_true")
ap.add_argument("--at", default=None)
ap.add_argument("--place", default="51.5,-0.1")
args = ap.parse_args()

mock.SETTINGS.update(json.loads(args.settings))
random.seed(args.seed)
os.makedirs(args.out, exist_ok=True)
for f in os.listdir(args.out):
    if f.endswith(".png"):
        os.remove(os.path.join(args.out, f))

# the plugin goes in a folder named the way the board names it
src = os.path.join(HERE, "..", "seaside")
root = os.path.join(os.path.abspath(args.out), "mocklib", "lib", "plugins")
os.makedirs(root, exist_ok=True)
target = os.path.join(root, "seaside")
if os.path.lexists(target):
    os.remove(target) if os.path.islink(target) else shutil.rmtree(target)
os.symlink(os.path.abspath(src), target)
plugin = __import__(target)
if args.at:
    import calendar
    sun = __import__(target + "/sun")
    lat, lng = (float(v) for v in args.place.split(","))
    when = calendar.timegm(time.strptime(args.at, "%Y-%m-%dT%H:%M"))
    plugin.cfg["sun"] = "local"
    sun.FORCE = (when, lat, lng)

times = {}


def timed(name, fn):
    def wrapped(*a):
        t0 = time.perf_counter()
        out = fn(*a)
        times.setdefault(name, []).append((time.perf_counter() - t0) * 1000)
        return out
    return wrapped


frame_ms = []
counts = []


def save(name):
    Image.frombytes("RGB", (128, 128), mock.frame_bytes()).save(os.path.join(args.out, name))


saved = 0
for visit in range(args.visits):
    if visit:
        mock.clock["ms"] += args.gap
    t_end = mock.clock["ms"] + args.seconds * 1000
    t_start = mock.clock["ms"] + (args.start if args.start is not None else args.seconds) * 1000
    n = 0
    while mock.clock["ms"] < t_end:
        mock.clock["ms"] += 33
        if args.profile and plugin.K is not None and not hasattr(plugin.K.water, "__wrapped_t"):
            for name in ("fronts", "water", "copy_rect", "sprite", "sky_comp"):
                w = timed(name, getattr(plugin.K, name))
                w.__wrapped_t = True
                setattr(plugin.K, name, w)
        ready = plugin.cur is not None and plugin.fade == 0 and not plugin.dark
        t0 = time.perf_counter()
        plugin.update()
        ms = (time.perf_counter() - t0) * 1000
        if ready:
            frame_ms.append(ms)
            T = plugin.cur.T
            P = plugin.K.P + plugin.K.P_CNT
            counts.append((T[P], T[P + 1], T[P + 2]))
        if args.start is not None and mock.clock["ms"] >= t_start and n % args.every == 0:
            save("v%02d_%04d.png" % (visit, n))
            saved += 1
        n += 1
    if args.start is None:
        save("v%02d.png" % visit)
        saved += 1

print("saved %d frames to %s" % (saved, args.out))
if args.profile and frame_ms:
    def stat(xs):
        return "mean %.2f, worst %.2f" % (sum(xs) / len(xs), max(xs))
    print("update() host ms over %d frames: %s" % (len(frame_ms), stat(frame_ms)))
    for name, xs in sorted(times.items()):
        print("  %-10s calls %5d  %s" % (name, len(xs), stat(xs)))
    for k, name in enumerate(("sea px", "water px", "sand px")):
        xs = [c[k] for c in counts]
        print("  %-10s mean %6.0f  worst %6d" % (name, sum(xs) / len(xs), max(xs)))
