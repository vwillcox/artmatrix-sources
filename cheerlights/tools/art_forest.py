"""The forest's board files from tools/forest3d.py's renders in art3d/forest:

    uv run -q --with pillow python tools/art_forest.py [--png previews/art]

cheerlights/forest.bin       the backdrop: the moonlit wood, and its light plane: the mushrooms'
                             caps and gills and the light they cast round them
cheerlights/forest_data.bin  DEPTH  how far each pixel is, a byte (log scale, 255 the sky)
                             PIX    the pixels the mushrooms light, 2 bytes each (little-endian),
                                    grouped by the cluster that lights each most
                             YG, YT per depth byte, the rows 0.15 m and 2.2 m above the floor
cheerlights/forestart.py     N (how many PIX), where each cluster's start, the clusters on screen,
                             the fireflies' depths
"""
import argparse
import math

from PIL import Image

import art3d

ap = argparse.ArgumentParser()
ap.add_argument("--png", default=None)
ap.add_argument("--gain", type=float, default=2.0)
args = ap.parse_args()

base = art3d.load("forest", "base", "RGB")
light = art3d.load("forest", "light", "RGB")
depth = art3d.load("forest", "depth", "RGBA")
info = art3d.info("forest", "forest")
R = base.width
k = R // 128

pic = art3d.shrink(base)
plane = art3d.linear(light.convert("L"), args.gain)
art3d.backdrop("forest", pic, plane, args.png)

# --- depth: a byte a pixel, the median of the render's pixels in it ---------------------------
NEAR, FAR_M = 0.5, 70.0


def enc(d):
    if d >= FAR_M:
        return 254
    return max(0, min(254, round(254 * math.log(max(d, NEAR) / NEAR) / math.log(FAR_M / NEAR))))


def dec(b):
    return NEAR * (FAR_M / NEAR) ** (b / 254)


def lin(v):
    v /= 255.0
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


dp = depth.load()
DM = info["depth_m"]
dist = [0.0] * 16384  # metres, inf for the sky
DEPTH = bytearray(16384)
for y in range(128):
    for x in range(128):
        ds = []
        for yy in range(y * k, y * k + k):
            for xx in range(x * k, x * k + k):
                q = dp[xx, yy]
                ds.append(lin(q[0]) * DM if q[3] > 128 and q[0] < 255 else math.inf)
        ds.sort()
        d = ds[len(ds) // 2]
        dist[y * 128 + x] = d
        DEPTH[y * 128 + x] = 255 if d == math.inf else enc(d)

# --- which cluster lights each lit pixel most ------------------------------------------------
M = info["camera"]
cam = [M[0][3], M[1][3], M[2][3]]
th = info["tan_half"]
cl_at = [c["at"] for c in info["clusters"]]
cl_e = [c["energy"] for c in info["clusters"]]


def ray(x, y):
    u = (x + 0.5 - 64) / 64 * th
    v = -(y + 0.5 - 64) / 64 * th
    d = [M[i][0] * u + M[i][1] * v - M[i][2] for i in range(3)]
    n = math.sqrt(sum(c * c for c in d))
    return [c / n for c in d]


lp = plane.load()
lit = []  # (cluster, pixel)
for y in range(128):
    for x in range(128):
        if lp[x, y] < 4:
            continue
        d = dist[y * 128 + x]
        if d == math.inf:
            d = 60.0
        r = ray(x, y)
        best, bk = -1.0, 0
        for kk, (c, e) in enumerate(zip(cl_at, cl_e)):
            w = [c[i] - cam[i] for i in range(3)]
            s = max(0.0, min(d, sum(w[i] * r[i] for i in range(3))))
            q = sum((w[i] - r[i] * s) ** 2 for i in range(3))
            score = e / (q + 0.03)
            if score > best:
                best, bk = score, kk
        lit.append((bk, y * 128 + x))
lit.sort()
N = len(lit)
PIX = bytearray()
for c, i in lit:
    PIX += bytes((i & 255, i >> 8))
START = [0] * (len(cl_at) + 1)  # cluster c's pixels are PIX[START[c]:START[c + 1]]
for c, i in lit:
    START[c + 1] += 1
for c in range(len(cl_at)):
    START[c + 1] += START[c]

# --- where fireflies may fly, by depth ------------------------------------------------------
rows = sorted(info["rows"])


def row_at(d, j):
    if d <= rows[0][0]:
        return rows[0][j]
    for a, b in zip(rows, rows[1:]):
        if d <= b[0]:
            f = (d - a[0]) / (b[0] - a[0])
            return a[j] + (b[j] - a[j]) * f
    return rows[-1][j]


YG = bytearray(256)
YT = bytearray(256)
for b in range(256):
    d = dec(min(b, 254))
    g = max(2, min(127, round(row_at(d, 1))))
    tp = max(0, min(g - 2, round(row_at(d, 2))))
    YG[b], YT[b] = g, tp

art3d.write_bin("forest", DEPTH, PIX, YG, YT)
art3d.write_data("forest", """
the glowing forest: N pixels the mushrooms light (their indexes are PIX in forest_data.bin,
cluster by cluster: cluster c's from START[c] to START[c + 1]), where each mushroom
cluster is on screen, and the depth bytes (see DEPTH in forest_data.bin) between which
fireflies fly, and nearer than which they are big.""",
                 N=N, START=tuple(START), CLUSTERS=tuple((round(c["screen"][0]), round(c["screen"][1])) for c in info["clusters"]),
                 B_NEAR=enc(2.2), B_FAR=enc(17.0), B_MID=enc(5.0))
print("forest: lit pixels", N, "per cluster", [b - a for a, b in zip(START, START[1:])], "sky",
      sum(1 for v in DEPTH if v == 255))
