"""The disco scene's art: turns the renders of tools/disco3d.py (art3d/disco) into the board's
files.

    uv run -q --with pillow --with numpy python tools/art_disco.py [--png previews/art]

Writes
  cheerlights/disco.bin       the backdrop: the room, its light plane the spotlights' beams
  cheerlights/disco_data.bin  the tables, one after another:
      SPOT   512 x 128 bytes: the mirror ball's spots, by azimuth (512 a turn) and elevation
             row as seen from the ball's centre, with the ball turned to 0
      TEX    16384 x u16: each pixel's row * 512 + azimuth, as seen from the ball's centre
      WALL   16384 bytes: how much of the ball's light reaches each pixel (0: none, or the
             ball itself)
      FACET  512 x 64 bytes: the ball's mirror tiles by longitude and latitude, 128 = as
             rendered, more a brighter tile, over 192 a glint
      BIDX, BLL (u16) and BCOV (bytes): the ball's pixels, their latitude * 512 +
             longitude, how much of each pixel the ball covers
      TSPR   the floor tiles' sprites for kern.paint
  cheerlights/discoart.py     where those are and the small constants

Turning the ball about the vertical turns its spots about the vertical through its centre,
nearly enough a shift in azimuth, so the board draws a pixel's spot from
SPOT[row * 512 + ((az - turn) & 511)]. The rows aren't even in elevation: each degree gets as
many rows as the pixels there need (the near floor most), worked out from the renders.
"""
import argparse
import math
import os
import random
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art3d as A  # noqa: E402

SC = "disco"
AZ = 512
EL = 128
FLAT = 64  # the facet texture's latitude rows

ap = argparse.ArgumentParser()
ap.add_argument("--png", default=None)
args = ap.parse_args()

info = A.info(SC, "disco3d")
S = info["size"]
k = S // 128
base = A.load(SC, "base", "RGB")
light = A.load(SC, "light", "L")
ids = A.load(SC, "id", "RGB")
glow = A.load(SC, "tile", "RGB")
pos = np.load(A.path(SC, "pos.npy")).astype(np.float64) * info["span"] + np.array(info["lo"])
wall = np.load(A.path(SC, "wall.npy"))[:, :, 0].astype(np.float64)
C = np.array(info["ball"]["c"])
idarr = np.asarray(ids).astype(int)


def mask(colour, tol=3):
    return np.all(np.abs(idarr - np.array(colour)) <= tol, axis=2)


def blocks(a):
    # (S, S, ...) to (128, 128, k*k, ...)
    sh = a.shape[2:]
    return a.reshape(128, k, 128, k, *sh).swapaxes(1, 2).reshape(128, 128, k * k, *sh)


# --- the backdrop ----------------------------------------------------------------------------
pic = A.shrink(base)
plane = A.linear(light, 2.6)
A.backdrop(SC, pic, plane, args.png)
plane_a = np.asarray(plane).astype(int)

# --- directions from the ball's centre ---------------------------------------------------------
ball_m = mask(info["ball"]["id"])
chain_m = mask(info["chain_id"])
d = pos - C
d /= np.linalg.norm(d, axis=2, keepdims=True)

# the ball's pixels: their normal's longitude and latitude, and cover
bb = blocks(ball_m)
cnt = bb.sum(axis=2)
nsum = (blocks(d) * bb[..., None]).sum(axis=2)
ys, xs = np.nonzero(cnt)
bidx, bll, bcov = [], [], []
for y, x in zip(ys, xs):
    n = nsum[y, x] / np.linalg.norm(nsum[y, x])
    lon = int(round(math.atan2(n[1], n[0]) / (2 * math.pi) * AZ)) & (AZ - 1)
    lat = min(FLAT - 1, max(0, int((math.asin(max(-1, min(1, n[2]))) / math.pi + 0.5) * FLAT)))
    bidx.append(y * 128 + x)
    bll.append(lat * AZ + lon)
    bcov.append(min(255, int(cnt[y, x] * 255 / (k * k) + 0.5)))
NB = len(bidx)

# the room's pixels: mean direction of the subpixels that aren't the ball or its chain
ok = ~(ball_m | chain_m)
ob = blocks(ok)
dm = (blocks(d) * ob[..., None]).sum(axis=2)
dm /= np.maximum(1e-9, np.linalg.norm(dm, axis=2, keepdims=True))
az = np.arctan2(dm[..., 1], dm[..., 0])
el = np.degrees(np.arctan2(dm[..., 2], np.hypot(dm[..., 0], dm[..., 1])))
frac = ob.mean(axis=2)
E = (blocks(wall) * ob).sum(axis=2) / np.maximum(1, ob.sum(axis=2))
ref = np.percentile(E[frac > 0.5], 92)
W = np.clip((E / ref) ** 0.65, 0, 1) * frac
W8 = (W * 255).astype(np.uint8)
W8[frac < 0.05] = 0

# --- elevation rows: as many a degree as the pixels there need ---------------------------------
valid = frac > 0.9
need = np.zeros((128, 128))
for dy, dx in ((0, 1), (1, 0)):
    a = el[: 128 - dy, : 128 - dx]
    b = el[dy:, dx:]
    v = valid[: 128 - dy, : 128 - dx] & valid[dy:, dx:]
    g = np.abs(a - b)
    g[(~v) | (g > 6)] = 0
    need[: 128 - dy, : 128 - dx] = np.maximum(need[: 128 - dy, : 128 - dx], g)
rho = np.full(180, 0.12)  # rows a degree, for each degree from -90
eb = np.clip((el + 90).astype(int), 0, 179)
for b_ in range(180):
    g = need[(eb == b_) & (need > 0.02)]
    if len(g) > 8:
        rho[b_] = min(2.5, max(0.12, np.percentile(1.0 / g, 80)))
rho = np.convolve(np.pad(rho, 3, mode="edge"), np.ones(7) / 7, mode="valid")
F = np.concatenate([[0], np.cumsum(rho)])
F *= (EL - 0.001) / F[-1]
EDGES = np.arange(-90, 91, dtype=float)
erow = np.clip(np.interp(el, EDGES, F).astype(int), 0, EL - 1)
arow = (np.round(az / (2 * math.pi) * AZ).astype(int)) & (AZ - 1)
TEX = (erow * AZ + arow).astype("<u2")
rows = np.diff(F)
print("rows a degree: floor %.2f, walls %.2f, ceiling %.2f" % (rows[90 - 55], rows[90], rows[90 + 45]))

# --- the spots: the reflections of the two spotlights in the ball's facets -------------------
rnd = np.random.default_rng(11)
STEP = 7.5  # degrees between rows of facets
nrm, bright = [], []
for r in range(int(180 / STEP)):
    lat = math.radians(-90 + STEP * (r + 0.5))
    m = max(1, int(round(360 * math.cos(lat) / STEP)))
    off = rnd.random()
    for q in range(m):
        lon = 2 * math.pi * (q + off) / m
        nrm.append((math.cos(lat) * math.cos(lon), math.cos(lat) * math.sin(lon), math.sin(lat)))
        bright.append(rnd.uniform(0.55, 1.0))
nrm = np.array(nrm)
nrm += rnd.normal(0, math.radians(0.6), nrm.shape)  # no ball is perfect
nrm /= np.linalg.norm(nrm, axis=1, keepdims=True)
bright = np.array(bright)
rays, rb = [], []
for sp in info["spots"]:
    dl = np.array(sp["d"])
    dn = nrm @ dl
    lit = dn < -0.05
    r_ = dl[None, :] - 2 * dn[lit, None] * nrm[lit]
    rays.append(r_)
    rb.append(bright[lit] * (0.55 + 0.45 * -dn[lit]))
rays = np.concatenate(rays)
rb = np.concatenate(rb)
print("facets %d, spots %d" % (len(nrm), len(rays)))

ecent = np.radians(np.interp(np.arange(EL) + 0.5, F, EDGES))
acent = np.arange(AZ) * 2 * math.pi / AZ
ce, ca = np.meshgrid(ecent, acent, indexing="ij")
tdir = np.stack([np.cos(ce) * np.cos(ca), np.cos(ce) * np.sin(ca), np.sin(ce)], axis=-1).reshape(-1, 3)
RAD = math.radians(1.9)  # a spot's radius
cmin = math.cos(RAD)
spot = np.zeros(len(tdir))
for i0 in range(0, len(tdir), 4096):
    dots = tdir[i0:i0 + 4096] @ rays.T
    th = np.sqrt(np.maximum(0, 2 * (1 - dots)))
    f = np.clip((RAD - th) / (RAD * 0.45), 0, 1)
    f = f * f * (3 - 2 * f)
    f[dots < cmin] = 0
    spot[i0:i0 + 4096] = (f * rb[None, :]).sum(axis=1)
SPOT = (np.clip(spot, 0, 1) * 255).astype(np.uint8)
print("spot texels lit %.0f%%" % (100 * (SPOT > 0).mean()))

# --- the ball's facets: rows of square mirror tiles, by longitude and latitude ---------------
NR = 14
fac = np.zeros((FLAT, AZ), np.uint8)
rows = []
for r in range(NR):
    lat = -90 + (r + 0.5) * 180 / NR
    m = max(3, int(round(30 * math.cos(math.radians(lat)))))
    vals = []
    for q in range(m):
        u = rnd.random()
        v = 205 + int(rnd.random() * 50) if u < 0.12 else (70 if u < 0.18 else int(rnd.uniform(110, 190)))
        vals.append(v)
    rows.append((m, rnd.random(), vals))
for li in range(FLAT):
    lat = (li + 0.5) / FLAT * NR
    r = min(NR - 1, int(lat))
    fl = lat - r
    m, off, vals = rows[r]
    for a in range(AZ):
        p = a / AZ * m + off
        q = int(p) % m
        fp = p - int(p)
        edge = min(fl, 1 - fl) * 180 / NR, min(fp, 1 - fp) * 360 / m * math.cos(math.radians(-90 + (li + 0.5) / FLAT * 180))
        e = min(edge)
        g = min(1.0, e / 2.2)  # mortar: dark lines between the tiles, soft
        fac[li, a] = int(28 + (vals[q] - 28) * g)

# --- the floor tiles' sprites ------------------------------------------------------------------
tiles = []
blob = bytearray()
for t in info["tiles"]:
    s = A.sprite(ids, tuple(t["id"]), base=glow)
    if s is None:
        continue
    x, y, w, h, data = s
    tiles.append((x, y, w, h, len(blob), t["i"], t["j"]))
    blob += data

# --- where the ball glints: the brightest of the light plane on each half of the ball ----------
glints = []
bx = info["ball"]["xy"][0]
for side in (-1, 1):
    best = None
    for i, c in zip(bidx, bcov):
        y, x = divmod(i, 128)
        if c > 200 and (x - bx) * side > 0 and (best is None or plane_a[y, x] > best[0]):
            best = (plane_a[y, x], x, y)
    if best:
        glints.append((int(best[1]), int(best[2])))

parts = [SPOT.tobytes(), TEX.tobytes(), W8.tobytes(), fac.tobytes(),
         np.array(bidx, "<u2").tobytes(), np.array(bll, "<u2").tobytes(), bytes(bcov)]
parts.append(bytes(-sum(len(p) for p in parts) % 4))
parts.append(bytes(blob))
n = A.write_bin(SC, *parts)
A.write_data(SC, """
The disco scene's constants; its tables are in disco_data.bin (see tools/art_disco.py).
NB: the ball's pixels. BALL: its centre and radius on the screen. TSPR: the tile sprites'
bytes, after PAD bytes. TILES: x, y, w, h, where in TSPR, column, row (0 nearest). GRID: the
dance floor's columns and rows. GLINTS: where the spotlights glint in the ball.
""", NB=NB, BALL=(int(round(info["ball"]["xy"][0])), int(round(info["ball"]["xy"][1])), 13),
    PAD=len(parts[-2]), TSPR=len(blob), TILES=tuple(tiles), GRID=tuple(info["grid"]), GLINTS=tuple(glints))
print("disco_data.bin %d bytes, %d ball pixels, %d tiles, glints %s" % (n, NB, len(tiles), glints))

if args.png:
    # a look at the tables: the wall light, and the spots at turn 0 on it, in red over the room
    os.makedirs(args.png, exist_ok=True)
    sp = SPOT.reshape(-1)[TEX.astype(int)].reshape(128, 128).astype(float) * W8 / 255
    pa = np.asarray(pic).astype(float)
    pa[..., 0] += plane_a * 1.0
    pa[..., 0] += sp
    pa[..., 1] += sp * 0.5
    pa[..., 2] += sp * 0.5
    Image.fromarray(np.clip(pa, 0, 255).astype(np.uint8)).save(os.path.join(args.png, "disco_spots.png"))
    Image.fromarray(W8).save(os.path.join(args.png, "disco_wall.png"))
