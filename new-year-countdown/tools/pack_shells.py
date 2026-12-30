"""Packs the rendered shells into new_year_countdown/shells.bin.

    uv run --with numpy --with pillow python tools/pack_shells.py RENDERS [SHEET.png]

A soft bloom is added, then each frame becomes runs of lit pixels, which the board adds to the
sky straight from here (black costs nothing). The file: how many kinds, frames in each; for each
kind its length in ms (2 bytes); for each frame of each kind where it starts (4 bytes), and one
more for the end; then the frames. A run: x, y, count, then count bytes: the top bit says which
of the two colours, the rest how bright. Little end first.
"""
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent.parent
KINDS = ("peony", "chrysanthemum", "willow", "palm", "saturn", "crossette", "strobe")
MS = (1900, 2300, 3200, 2600, 1900, 2000, 2600)  # LENGTH in shells3d.py
FLOOR = 5  # of 127: dimmer than this isn't worth a pixel
renders = Path(sys.argv[1])


def blur(a, r):
    k = np.exp(-0.5 * (np.arange(-int(3 * r) - 1, int(3 * r) + 2) / r) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        a = np.apply_along_axis(lambda v: np.convolve(v, k, "same"), axis, a)
    return a


def bloom(a):
    return a + 0.30 * blur(a, 1.1) + 0.22 * blur(a, 3.0)


body, starts, sheet = bytearray(), [], []
for kind in KINDS:
    frames = np.load(renders / (kind + ".npy"))
    row = []
    for i, f in enumerate(frames):
        g = bloom(f)
        total = g.sum(2)
        level = np.round(127 * (1 - np.exp(-2.3 * total))).astype(int)
        second = g[:, :, 1] > g[:, :, 0]
        starts.append(len(body))
        for y in range(96):
            x = 0
            while x < 96:
                if level[y, x] < FLOOR:
                    x += 1
                    continue
                n = x
                while n < 96 and level[y, n] >= FLOOR:
                    n += 1
                body += bytes((x, y, n - x)) + bytes((level[y, x:n] | (second[y, x:n] * 128)).tolist())
                x = n
        if i % 5 == 3:
            v = level[:, :, None] / 127
            c = np.where(second[:, :, None], (255, 200, 60), (60, 120, 255))
            row.append(np.clip(c * np.minimum(1, v * 1.6) + 255 * np.maximum(0, v - 0.62) * 1.6, 0, 255).astype(np.uint8))
    sheet.append(np.hstack(row))
n = len(frames)
starts.append(len(body))
head = bytes((len(KINDS), n)) + struct.pack("<%dH" % len(KINDS), *MS) + struct.pack("<%dI" % len(starts), *starts)
(HERE / "new_year_countdown" / "shells.bin").write_bytes(head + body)
print("shells.bin: %d kB; biggest frame %d bytes" % ((len(head) + len(body)) // 1024, max(b - a for a, b in zip(starts, starts[1:]))))
if len(sys.argv) > 2:
    im = Image.fromarray(np.vstack(sheet))
    im.resize((im.width * 2, im.height * 2), 0).save(sys.argv[2])
