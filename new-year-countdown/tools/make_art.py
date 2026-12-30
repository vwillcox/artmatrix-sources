"""Makes new_year_countdown/art.bin: the night city (CheerLights Scenes' fireworks backdrop:
palette, indexes and sky mask, 33792 bytes), then ten neon digits, each 40 x 56 bytes of
distance from the middle of the tube (0..255 is 0..16 px). zlib-packed after b"CLZ1".

    uv run --with numpy python tools/make_art.py
"""
import math
import zlib
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent
CITY = HERE.parent / "cheerlights" / "cheerlights" / "fireworks.bin"


def arc(cx, cy, rx, ry, a0, a1):
    # degrees, 0 right, 90 down
    n = 40
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)),
             cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


def curve(a, b, c):
    return [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * b[0] + t * t * c[0],
             (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * b[1] + t * t * c[1]) for t in [i / 30 for i in range(31)]]


# strokes in a box 20 wide and 36 tall
six = [curve((0, 25.5), (0.5, 9), (14, 0)), arc(10, 26, 10, 10, 0, 360)]
DIGITS = [
    [arc(10, 10, 10, 10, 180, 360) + arc(10, 26, 10, 10, 0, 180) + [(0, 10)]],
    [[(4, 7), (11, 0), (11, 36)]],
    [arc(10, 10, 10, 10, 190, 395) + [(0, 36), (20, 36)]],
    [arc(9.5, 9, 9, 9, 200, 450), arc(9.5, 27 - 0.0, 10.5, 9, 270, 520)],
    [[(15, 36), (15, 0), (0, 25), (20, 25)]],
    [[(18, 0), (3, 0), (1.5, 16)] + arc(9, 24.5, 11, 11.5, 227, 510)],
    six,
    [[(0, 0), (20, 0), (7, 36)]],
    [arc(10, 8.5, 8.5, 8.5, 0, 360), arc(10, 26.5, 10, 9.5, 0, 360)],
    [[(20 - x, 36 - y) for x, y in s] for s in six],
]

yy, xx = np.mgrid[0:56, 0:40].astype(float)
out = bytearray(CITY.read_bytes())
assert len(out) == 33792
for strokes in DIGITS:
    d = np.full((56, 40), 99.0)
    for s in strokes:
        for (ax, ay), (bx, by) in zip(s, s[1:]):
            ax, ay, bx, by = ax + 10, ay + 10, bx + 10, by + 10
            dx, dy = bx - ax, by - ay
            n = dx * dx + dy * dy
            t = np.clip(((xx - ax) * dx + (yy - ay) * dy) / n, 0, 1) if n else 0
            d = np.minimum(d, np.hypot(xx - ax - t * dx, yy - ay - t * dy))
    out += np.clip(d * 16, 0, 255).astype(np.uint8).tobytes()
data = b"CLZ1" + zlib.compress(bytes(out), 9)
(HERE / "new_year_countdown" / "art.bin").write_bytes(data)
print("art.bin: %d bytes, %d unpacked" % (len(data), len(out)))
