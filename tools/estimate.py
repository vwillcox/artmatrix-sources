"""Estimates Last Light's frame time on the board from a run on this computer: the
Python time per frame (scaled by a ratio measured against Vortex, whose frames on the
board are known) plus the viper helpers' pixel work (counted, at a cost per pixel) plus
the background copy. Only a guide: cap/run.sh measures the real thing.

    uv run --with pillow --with numpy python tools/estimate.py [wave] [skill] [seconds] [glow=on]

Assumptions (see README): Python runs about 110x slower on the board than here; a pixel
added onto the framebuffer costs about 0.3 us, one simply written about 0.15 us, each
call into a helper about 10 us; the background copy 1.75 ms (measured for RetroRail).
"""
import gc
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import mock  # noqa: E402

RATIO = 110.0
ADD_US = 0.3
PUT_US = 0.15
CALL_US = 10.0
COPY_MS = 1.75

wave = int(sys.argv[1]) if len(sys.argv) > 1 else 15
skill = sys.argv[2] if len(sys.argv) > 2 else "expert"
seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 60
opts = dict(a.split("=") for a in sys.argv[4:] if "=" in a)
mock.SETTINGS.update(dict({"skill": skill, "glow": "on"}, **opts))
random.seed(4)
plugin = __import__(str(ROOT / "last_light"))
plugin.SAVE = "/tmp/claude-1000/-home-vwillcox-Projects-artmatrix-plugins/8fe2561f-3f27-4f65-9257-5636b1e09e1d/scratchpad/last_light_est.json"

work = {"add": 0, "put": 0, "calls": 0}
per = {}


def add(n, kind="add", name=""):
    work[kind] += n
    work["calls"] += 1
    per[name] = per.get(name, 0) + 1


def k_streak(fb, p, x0, y0, x1, y1, *a):
    add(max(abs(x1 - x0), abs(y1 - y0)) + 1, "add", "streak")


def k_ring(fb, p, cx, cy, r, *a):
    add(int(6.3 * max(1, r)), "add", "ring")


def k_glow(fb, p, cx, cy, r, *a):
    add(int(3.2 * (r * r + r)) + 1, "add", "glow")


def k_line(fb, p, x0, y0, x1, y1, ink):
    add(max(abs(x1 - x0), abs(y1 - y0)) + 1, "put", "line")


def k_parts(fb, p, ps, *a):
    n = ps[0]
    # move them as the real helper would, roughly, so they burn out
    for i in range(n):
        ps[5 + i * 6] -= int(a[0])
    out = 0
    for i in range(n):
        b = 1 + i * 6
        if ps[b + 4] > 0:
            o = 1 + out * 6
            ps[o:o + 6] = ps[b:b + 6]
            out += 1
    ps[0] = out
    return n


def k_sparks(fb, p, ps, dt, *a):
    add(k_parts(fb, p, ps, dt), "add", "sparks")


def k_smoke(fb, p, ps, dt):
    add(4 * k_parts(fb, p, ps, dt), "add", "smoke")


def k_ripple(fb, bg, p, y0, y1, *a):
    add((y1 - y0) * 128, "put", "ripple")


def k_stars(fb, p, st, phase):
    add(st[0], "add", "stars")


def k_pixels(fb, p, pts):
    add(pts[0], "put", "pixels")


def k_fade(fb, n, keep):
    add(n, "put", "fade")


def k_sky(buf, x0, x1, y0, y1, rows):
    add((x1 - x0) * (y1 - y0), "put", "sky")


def k_rect(buf, x0, y0, w, h, *a):
    add(max(0, w) * max(0, h), "put", "rect")


def k_reflect(buf, x0, x1, top, rows, *a):
    add((x1 - x0) * rows * 2, "put", "reflect")


def k_tower(fb, p, x, y, w, h, *a):
    add(w * h, "put", "tower")


def k_dots(fb, p, x0, y0, cols, start, n, ink):
    add(n + start // 4, "put", "dots")


KERNELS = {"streak": k_streak, "ring": k_ring, "glow": k_glow, "line": k_line, "sparks": k_sparks,
           "smoke": k_smoke, "ripple": k_ripple, "stars": k_stars, "pixels": k_pixels, "fade": k_fade,
           "sky": k_sky, "rect": k_rect, "reflect": k_reflect, "tower": k_tower, "dots": k_dots}
sums = {"pc": 0.0, "board_us": 0.0}


def timed(fn):
    # the pilot's sums run as plain Python here but as viper on the board: time them,
    # so that time can be swapped for a viper estimate (a call, and 4 looks a threat)
    def f(tb, n, *a):
        t0 = time.perf_counter()
        r = fn(tb, n, *a)
        sums["pc"] += time.perf_counter() - t0
        sums["board_us"] += CALL_US + n * 4 * 0.1
        return r
    return f


stubbed = False
started = False
gc.disable()  # this computer's collector would show up as spikes the board doesn't share
rows = []
for i in range(int(seconds * 30)):
    mock.clock["ms"] += 33
    if not stubbed and plugin.parts.get("vec") is not None:
        for name, fn in KERNELS.items():
            setattr(plugin.parts["vec"], name, fn)
        for name in ("near", "cover", "middle"):
            setattr(plugin.parts["vec"], name, timed(getattr(plugin.parts["vec"], name)))
        stubbed = True
    for k in work:
        work[k] = 0
    per.clear()
    sums["pc"] = 0.0
    sums["board_us"] = 0.0
    t0 = time.perf_counter()
    plugin.update()
    py = time.perf_counter() - t0 - sums["pc"]
    g = plugin.game
    if g is None:
        continue
    if not started:
        g.wave = wave - 1
        g.next_wave(first=True)
        started = True
        continue
    st = "ladder" if plugin.ladder_t >= 0 else plugin.parts["game"].STATE_NAMES[g.state]
    py_ms = py * 1000 * RATIO
    px_ms = (work["add"] * ADD_US + work["put"] * PUT_US + work["calls"] * CALL_US + sums["board_us"]) / 1000
    total = py_ms + px_ms + COPY_MS
    rows.append((total, py_ms, px_ms, st, g.wave, len(g.threats), len(g.blooms), len(g.flares), dict(per)))
rows.sort(key=lambda r: r[0])
n = len(rows)
mean = sum(r[0] for r in rows) / n
print("wave %d on, %s, %d frames: estimated board frame mean %.1f ms, 90%% %.1f ms, 99%% %.1f ms, worst %.1f ms" % (
    wave, skill, n, mean, rows[int(n * 0.9)][0], rows[int(n * 0.99)][0], rows[-1][0]))
for r in rows[-3:] + [rows[int(n * 0.99)]]:
    print("  heavy: %.1f ms (python %.1f, helpers %.1f, copy %.2f) %s wave %d, %d threats, %d rings, %d flares, calls %s" % (
        r[0], r[1], r[2], COPY_MS, r[3], r[4], r[5], r[6], r[7], r[8]))
