"""Makes seaside/tex.bin: four tileable 128x128 greyscale tiles, one byte a pixel, that the
plugin combines with random offsets and scales into each scene.

    uv run --with numpy python tools/make_textures.py

  0  ripples  the shading of small waves on the water, their crests mostly along the shore
  1  lace     foam: low along the edges of bubble cells, high in their middles, so foam
              that is thinning out breaks into a lacy net
  2  fbm      soft cloudy noise, for patches on the sand, drying and the clouds' edges
  3  grain    white noise, for sand grains, sparkles and dithering
"""
import os

import numpy as np

N = 128
rng = np.random.default_rng(20261123)
ys, xs = np.mgrid[0:N, 0:N].astype(np.float64)


def norm(a, lo=0.0, hi=255.0):
    a = (a - a.min()) / (a.max() - a.min())
    return lo + a * (hi - lo)


def ripples():
    # wave trains with whole numbers of waves across the tile, so it tiles. most run
    # towards the shore (crests across the screen), a few at an angle
    h = np.zeros((N, N))
    hx = np.zeros((N, N))
    hy = np.zeros((N, N))
    for _ in range(26):
        ky = int(rng.integers(3, 15))
        kx = int(rng.integers(-5, 6))
        if rng.random() < 0.25:
            kx = int(rng.integers(-11, 12))
        amp = 1.0 / (kx * kx + ky * ky) ** 0.6
        ph = rng.random() * 2 * np.pi
        arg = 2 * np.pi * (kx * xs + ky * ys) / N + ph
        h += amp * np.sin(arg)
        hx += amp * np.cos(arg) * kx
        hy += amp * np.cos(arg) * ky
    # the slope towards the viewer catches the bright sky low down: shading, with
    # a gentle curve so bright glints are sparser than dark troughs
    s = hy * 1.0 + hx * 0.35
    s = (s - s.mean()) / s.std()
    s = np.tanh(s * 0.8)
    return norm(s, 4, 251)


def lace():
    # worley noise F2-F1 (wrapped), small near cell borders, with soft noise so the net
    # thins into patches rather than cracks
    def worley(count):
        px = rng.random(count) * N
        py = rng.random(count) * N
        d = np.full((2, N, N), 1e9)
        for x0, y0 in zip(px, py):
            dx = np.abs(xs - x0)
            dx = np.minimum(dx, N - dx)
            dy = np.abs(ys - y0)
            dy = np.minimum(dy, N - dy)
            dist = np.sqrt(dx * dx + dy * dy * 1.6)
            closer = dist < d[0]
            d[1] = np.where(closer, d[0], np.minimum(d[1], dist))
            d[0] = np.where(closer, dist, d[0])
        return d[1] - d[0]

    v = np.minimum(worley(330) / 3.6, 1.0) ** 0.6 * 0.55 + value_noise(32) * 0.3 + value_noise(64) * 0.15
    return norm(v, 0, 255)


def value_noise(cells):
    g = rng.random((cells, cells))
    t = np.linspace(0, cells, N, endpoint=False)
    i0 = np.floor(t).astype(int)
    f = t - i0
    f = f * f * (3 - 2 * f)
    i1 = (i0 + 1) % cells
    a = g[np.ix_(i0, i0)]
    b = g[np.ix_(i0, i1)]
    c = g[np.ix_(i1, i0)]
    d = g[np.ix_(i1, i1)]
    fy = f[:, None]
    fx = f[None, :]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def fbm():
    v = np.zeros((N, N))
    amp = 1.0
    for cells in (4, 8, 16, 32, 64):
        v += amp * value_noise(cells)
        amp *= 0.55
    return norm(v, 0, 255)


def grain():
    return rng.integers(0, 256, (N, N)).astype(np.float64)


tiles = [ripples(), lace(), fbm(), grain()]
out = b"".join(np.clip(np.round(t), 0, 255).astype(np.uint8).tobytes() for t in tiles)
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "seaside", "tex.bin")
with open(path, "wb") as f:
    f.write(out)
print("wrote", os.path.normpath(path), len(out), "bytes")
