"""The lighthouse's board files from tools/lighthouse3d.py's renders in art3d/lighthouse:

    uv run -q --with pillow --with numpy python tools/art_lighthouse.py [--png previews/art]

cheerlights/lighthouse.bin       the backdrop: the render over a painted night sky (stars, the
                                 moon behind thin cloud), and its light plane: the lantern's
                                 steady glow and what of the beam's light never goes out
cheerlights/lighthouse_data.bin  the beam: as the lamp turns, each pixel's light rises and
                                 falls in a bump or two, and the bumps are kept, not the 96
                                 frames: where in the turn each peaks (u16, 4096 a turn), its
                                 pixel (u16), how high (u8) and how wide before and after (u8
                                 steps of INV). They are sorted by how far round the turn they
                                 show, then where they peak, so the board looks only at those
                                 near the beam. Then a drifting mist texture, the surf's pixels
                                 and the cottage windows' light.
cheerlights/lighthouseart.py     where the lamp, stars and windows are, the bumps' classes and widths
"""
import argparse
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

import art3d

ap = argparse.ArgumentParser()
ap.add_argument("--png", default=None)
args = ap.parse_args()

S = "lighthouse"
base = art3d.load(S, "base", "RGBA")
light = art3d.load(S, "light", "RGBA")
wins = art3d.load(S, "windows", "RGBA")
info = art3d.info(S, "lighthouse")
rays = np.array(art3d.info(S, "rays"), dtype=np.float64)  # 16384 x (class, x, y, z)
shore = np.array(art3d.info(S, "shore"), dtype=np.float64)
R = base.width
k = R // 128
rng = random.Random(3)
nrng = np.random.default_rng(3)
cls = rays[:, 0].astype(int)

# --- the sky: deep blue, paler low down in the mist; the moon behind thin cloud ----------------

sky = np.zeros((R, R, 3))
yy = np.arange(R)[:, None] / R
for c, (top, low) in enumerate(((5, 14), (8, 20), (20, 40))):
    sky[:, :, c] = top + (low - top) * np.clip(yy / 0.6, 0, 1) ** 1.5
mx, my = info["moon"][0] * k, info["moon"][1] * k
X, Y = np.meshgrid(np.arange(R) + 0.5, np.arange(R) + 0.5)
dm = np.hypot(X - mx, Y - my) / k  # board px from the moon


def periodic_noise(h, w, sx, sy, seed):
    # smooth noise that wraps, features about sx x sy px
    g = np.random.default_rng(seed).normal(size=(h, w))
    fy = np.fft.fftfreq(h)[:, None]
    fx = np.fft.fftfreq(w)[None, :]
    f = np.fft.ifft2(np.fft.fft2(g) * np.exp(-((fx * sx) ** 2 + (fy * sy) ** 2) * 4)).real
    f -= f.min()
    return f / f.max()


# thin cloud: streaks of noise, lit silver near the moon
cl = periodic_noise(R, R, 90 * k / 4, 14 * k / 4, 7) * 0.6 + periodic_noise(R, R, 30 * k / 4, 6 * k / 4, 8) * 0.4
band = np.exp(-((Y / k - 22) / 16) ** 2)  # a bank across the moon's height
cloud = np.clip((cl - 0.45) * 3.2, 0, 1) * band
lit = 0.25 + 1.6 * np.exp(-dm / 9.0)
for c, v in enumerate((60, 66, 84)):
    sky[:, :, c] = sky[:, :, c] * (1 - 0.6 * cloud) + cloud * v * lit
# the moon: a disc with a few darker seas, its halo in the cloud
disc = np.clip(4.2 - dm, 0, 1)
mare = periodic_noise(R, R, 6 * k, 6 * k, 9)
moon_rgb = np.stack([226 - 40 * mare, 228 - 38 * mare, 214 - 30 * mare], -1)
halo = 70 * np.exp(-dm / 5.0) + 26 * np.exp(-dm / 16.0)
veil = 1 - 0.45 * cloud  # the cloud in front of it
for c, h in enumerate((0.85, 0.9, 1.0)):
    sky[:, :, c] = sky[:, :, c] * (1 - disc) + disc * moon_rgb[:, :, c] * veil + halo * h
sky_img = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8))

# the render over it, the moon and its halo again on top (the mist dims them less than its
# alpha says: it glows towards the moon)
pic = art3d.over(sky_img, base)
pa = np.asarray(pic).astype(np.float64)
alpha = np.asarray(base.getchannel("A")).astype(np.float64) / 255
for c, h in enumerate((0.85, 0.9, 1.0)):
    pa[:, :, c] += (disc * moon_rgb[:, :, c] * veil * 0.75 + halo * h * 0.5) * alpha
pic = art3d.shrink(Image.fromarray(np.clip(pa, 0, 255).astype(np.uint8)))
lum = np.asarray(pic.convert("L")).astype(np.float64).reshape(-1)  # for the glint, below
# the moon's glint on the water renders broad and bright: soften its highlights; and the
# whole a little darker and firmer, so the beam stands out in the mist
q = np.asarray(pic).astype(np.float64)
lq = q.mean(2)
KNEE = 70.0
soft = np.where((cls == 1).reshape(128, 128) & (lq > KNEE), (KNEE + (lq - KNEE) * 0.45) / np.maximum(lq, 1), 1.0)
q = 255 * (q * soft[:, :, None] / 255) ** 1.15 * 0.92
pic = Image.fromarray(np.clip(q, 0, 255).astype(np.uint8))

# stars, sharp single pixels in clear sky, fewer low down and near the moon
px = pic.load()
a128 = np.asarray(art3d.shrink(base.getchannel("A"))).astype(np.float64) / 255
stars = []
for _ in range(150):
    x, y = rng.randrange(128), rng.randrange(70)
    if cls[y * 128 + x] != 0 or math.hypot(x - info["moon"][0], y - info["moon"][1]) < 14:
        continue
    b = rng.uniform(0.25, 1.0) ** 2 * (1 - 0.75 * a128[y, x]) * (1 - y / 80)
    r, g, bb = px[x, y]
    v = int(210 * b)
    px[x, y] = (min(255, r + v), min(255, g + v), min(255, bb + int(v * 1.1)))
    stars.append((b, x, y))
stars.sort(reverse=True)
twinkle = [(x, y) for b, x, y in stars[:12]]

# --- the light plane: the lantern's glow, plus the beam's light that is always there --------

lt = Image.new("RGB", (R, R))
lt.paste(light.convert("RGB"), mask=light.getchannel("A"))
plane = np.asarray(art3d.linear(lt.convert("L"), 2.4)).astype(np.float64)

# --- the beam: a bump a pixel ---------------------------------------------------------------

N = info["frames"]
B = info["beam"]
frames = []
for i in range(N):
    im = art3d.load(S, "beam_%02d" % i)
    a = np.asarray(im).astype(np.float64) / 65535
    if B != 128:
        a = np.asarray(Image.fromarray(a.astype(np.float32), "F").resize((128, 128), Image.BOX))
    frames.append(a.reshape(-1))
F = np.array(frames)  # N x 16384, linear light
F = (np.roll(F, 1, 0) + 2 * F + np.roll(F, -1, 0)) / 4  # a little smoothing round the turn
peak = F[3:N - 2].max(0)
LREF = float(np.percentile(peak[peak > 0.002], 85.0))
GAMMA = 0.58
T = np.clip(255 * (F / LREF) ** GAMMA, 0, 255)  # toned: as the board adds it
floor = np.percentile(T, 30, axis=0)  # what's there most of the turn: kept steady, in the light plane
G = np.maximum(0.0, T - floor)
plane += floor.reshape(128, 128) * 0.8
plane[(cls == 1).reshape(128, 128)] *= 0.55  # the lantern's reflection in the sea, quieter

UNIT = 4096 / N  # board units of turn a frame
SIG0, SIG1 = 10.0, 1400.0  # the narrowest and widest bump's sigma, board units
INV = [int(round(256 * 64 / (3 * SIG0 * (SIG1 / SIG0) ** (j / 255)))) for j in range(256)]
CLASS = (64, 128, 256, 512, 1024)  # bumps showing no further than these from their peak (4096 a turn)
VISIBLE = 16  # what counts as showing
FAINT = 34  # wide bumps lose this much (and the dimmest go): they cost the board a lot for what they show


SIGF = SIG0 * (SIG1 / SIG0) ** (np.arange(256) / 255) / UNIT  # the 256 widths, in frames


def prof(x):
    return np.where(x < 3, np.exp(-0.5 * x * x), 0.0)


def side(g, kc, c, A, step):
    # the width (a level) that best fits the bump's side from its peak kc going step, over
    # the samples while they keep falling (another bump may rise beyond)
    ds, vs = [], []
    prev = g[kc]
    for j in range(1, N // 2):
        k = (kc + step * j) % N
        v = g[k]
        if v > prev + 0.06 * A + 1.0:
            break
        ds.append(abs(kc + step * j - c))
        vs.append(v)
        prev = min(prev, v)
    if not ds:
        return 0, np.zeros(0), np.zeros(0)
    ds, vs = np.array(ds), np.array(vs)
    err = ((vs[None, :] - A * prof(ds[None, :] / SIGF[:, None])) ** 2).sum(1)
    return int(np.argmin(err)), ds, vs


def fit(g):
    # the biggest bump in g: (peak, centre in frames, width levels before and after)
    kc = max(range(N), key=g.__getitem__)
    y0, ym, yp = g[kc], g[(kc - 1) % N], g[(kc + 1) % N]
    den = ym - 2 * y0 + yp
    dl = 0.0 if den >= 0 else max(-0.5, min(0.5, 0.5 * (ym - yp) / den))
    A = y0 - 0.25 * (ym - yp) * dl
    c = kc + dl
    l, dsl, vsl = side(g, kc, c, A, -1)
    r, dsr, vsr = side(g, kc, c, A, 1)
    # the height that fits best with those widths
    p = np.concatenate([[prof(np.array([abs(dl)]) / SIGF[r if dl < 0 else l])[0]], prof(dsl / SIGF[l]), prof(dsr / SIGF[r])])
    v = np.concatenate([[y0], vsl, vsr])
    A = max(A * 0.7, min(A * 1.3, float((p * v).sum() / max(1e-9, (p * p).sum()))))
    return A, c % N, l, r


def bumps(A, c, l, r):
    d = (np.arange(N) - c) % N
    d = np.where(d > N / 2, d - N, d)
    s = np.where(d > 0, SIGF[r], SIGF[l])
    return A * prof(np.abs(d) / s)


lobes = []  # (pixel, peak, centre, width before, width after); a pixel has one or two
for i in range(16384):
    ga = G[:, i]
    if ga.max() < 12:
        continue
    g = ga.tolist()
    one = fit(g)
    b1 = bumps(*one)
    res = np.maximum(0.0, ga - b1)
    two = None
    if res.max() > max(6.0, 0.12 * one[0]):
        two = fit(res.tolist())
        # and the first again, without the second
        one = fit(np.maximum(0.0, ga - bumps(*two)).tolist())
    lobes.append((i,) + one)
    if two and two[0] >= 12:
        lobes.append((i,) + two)

# the board's tables: the bumps in three classes by width, each sorted by where it peaks,
# with the first of each 64th of the turn
groups = [[] for _ in range(len(CLASS) + 1)]
for i, A, c, l, r in lobes:
    w = SIGF[max(l, r)] * UNIT * min(3.0, math.sqrt(2 * math.log(max(1.01, A / VISIBLE))))
    if w > 256:
        A -= FAINT
        w = SIGF[max(l, r)] * UNIT * min(3.0, math.sqrt(2 * math.log(max(1.01, A / VISIBLE))))
    if A < 1.2 * VISIBLE:
        continue
    groups[sum(1 for c in CLASS if w > c)].append(
        (int(round(c * UNIT)) & 4095, i, int(min(255, round(A))), l, r))
E = []
START = []
for grp in groups:
    grp.sort()
    at = len(E)
    for b in range(64):
        START.append(at + sum(1 for e in grp if e[0] < b * 64))
    START.append(at + len(grp))
    E += grp
NE = len(E)
e_cen = np.array([e[0] for e in E], np.uint16)
e_idx = np.array([e[1] for e in E], np.uint16)
e_amp = np.array([e[2] for e in E], np.uint8)
e_wl = np.array([e[3] for e in E], np.uint8)
e_wr = np.array([e[4] for e in E], np.uint8)
print("beam: LREF %.3f, %d bumps %s on %d px" % (LREF, NE, [len(g) for g in groups], len(set(e[1] for e in E))))


def rebuild(th):
    # the beam at th (4096 a turn) as the board draws it, without the mist
    bump = [int(255 * math.exp(-0.5 * (3 * k / 64) ** 2)) for k in range(64)]
    out = np.zeros(16384)
    for c, i, a, l, r in E:
        d = (th - c) & 4095
        s = INV[r]
        if d >= 2048:
            d = 4096 - d
            s = INV[l]
        k = (d * s) >> 8
        if k < 64:
            out[i] += (a * bump[k]) >> 8
    return out

art3d.backdrop(S, pic, Image.fromarray(np.clip(plane, 0, 255).reshape(128, 128).astype(np.uint8)), args.png)

# --- drifting mist, to break up the beam -----------------------------------------------------

mist = periodic_noise(64, 128, 26, 9, 11)
mist = (150 + 105 * mist).astype(np.uint8)

# --- the surf ---------------------------------------------------------------------------------

LAMBDA = 15.0  # metres between crests
xs, ys, zs = rays[:, 1], rays[:, 2], rays[:, 3]
camx, camy = -52.0, -150.0


def shore_dist(xy):
    out = np.empty(len(xy))
    for s in range(0, len(xy), 512):
        d = np.hypot(xy[s:s + 512, None, 0] - shore[None, :, 0], xy[s:s + 512, None, 1] - shore[None, :, 1])
        out[s:s + 512] = d.min(1)
    return out


xy = np.stack([xs, ys], 1)
dist = shore_dist(xy)
blob = periodic_noise(128, 128, 9, 5, 12).reshape(-1)  # patchy foam, in screen space
fine = nrng.random(16384)
wob = periodic_noise(128, 128, 20, 12, 13).reshape(-1)
far = np.hypot(xs - camx, ys - camy)
surf = []  # (index | type << 14, phase, amplitude)
for i in range(16384):
    c = cls[i]
    ph = (dist[i] + 0.45 * xs[i] + 7 * wob[i]) / LAMBDA
    if c == 1:
        if far[i] > 700:
            continue
        brk = max(0.0, 1 - dist[i] / 13) ** 0.8 * (0.45 + 0.55 * blob[i]) * (0.8 + 0.2 * fine[i])
        opn = 0.35 * min(1.0, 70 / far[i]) * max(0.0, blob[i] - 0.45) * 2
        a = 255 * max(brk, opn)
        if lum[i] > 140 and dist[i] > 14:  # the moon's glint: twinkles instead
            surf.append((i | 2 << 14, rng.randrange(256), int(min(255, (lum[i] - 120) * 0.9))))
            continue
        if a >= 24:
            surf.append((i | 0 << 14, int(ph * 256) & 255, int(min(255, a))))
    elif c == 2 and zs[i] < 4.5 and dist[i] < 6:
        a = 255 * (1 - zs[i] / 4.8) * (0.35 + 0.65 * blob[i]) * (0.6 + 0.4 * fine[i])
        if a >= 40:
            surf.append((i | 1 << 14, int((ph - zs[i] * 0.06) * 256) & 255, int(min(255, a))))
NS = len(surf)
sidx = np.array([s[0] for s in surf], np.uint16)
sph = np.array([s[1] for s in surf], np.uint8)
sam = np.array([s[2] for s in surf], np.uint8)
print("surf: %d px (%d sea, %d rock, %d glint)" % (NS, sum(1 for s in surf if s[0] >> 14 == 0),
                                                 sum(1 for s in surf if s[0] >> 14 == 1), sum(1 for s in surf if s[0] >> 14 == 2)))

# --- the cottage's windows: channel k of the windows render is window k's light --------------

wl = Image.new("RGB", (R, R))
wl.paste(wins.convert("RGB"), mask=wins.getchannel("A"))
spr = bytearray()
windows = []
for ch in range(3):
    p = np.asarray(art3d.linear(wl.getchannel(ch), 3.0)).copy()
    wx, wy = info["windows"][ch]
    near = np.zeros_like(p)
    near[max(0, int(wy) - 5):int(wy) + 6, max(0, int(wx) - 5):int(wx) + 6] = 1
    p = p * near  # just round the window: not its reflection far below in the sea
    on = np.argwhere(p >= 3)
    y0, x0 = on.min(0)
    y1, x1 = on.max(0) + 1
    windows.append((int(x0), int(y0), int(x1 - x0), int(y1 - y0), len(spr)))
    spr += p[y0:y1, x0:x1].astype(np.uint8).tobytes()

size = art3d.write_bin(S, e_cen.astype("<u2").tobytes(), e_idx.astype("<u2").tobytes(), e_amp.tobytes(),
                       e_wl.tobytes(), e_wr.tobytes(), mist.tobytes(), sidx.astype("<u2").tobytes(), sph.tobytes(),
                       sam.tobytes(), bytes(spr))
art3d.write_data(S, """
the lighthouse: the lamp on screen; NE bumps of the beam, in three classes by width (CLASS,
sigmas in 4096ths of a turn), START the first of each class's 64 parts of the turn and its
end; INV the 256 widths, as d * INV[w] >> 8 = the index into a 64-step profile over three
sigmas; NS surf pixels; the cottage's windows (x, y, w, h, offset into the sprites); stars
that twinkle; SPR, the sprites' total size.""",
                 LAMP=(round(info["lamp"][0]), round(info["lamp"][1])), NE=NE, CLASS=CLASS, START=tuple(START),
                 INV=tuple(INV), NS=NS, WINDOWS=tuple(windows), SPR=len(spr), STARS=tuple(twinkle))
print("lighthouse: data %d bytes" % size)
if args.png:
    # the beam rebuilt as the board will (top) against the renders (below)
    ks = [0, 4, 12, 24, 36, 48, 66, 84]
    chk = Image.new("L", (128 * len(ks), 256))
    for j, kk in enumerate(ks):
        chk.paste(Image.fromarray(np.clip(rebuild(int(kk * UNIT)), 0, 255).reshape(128, 128).astype(np.uint8)), (128 * j, 0))
        chk.paste(Image.fromarray(np.clip(G[kk], 0, 255).reshape(128, 128).astype(np.uint8)), (128 * j, 128))
    chk.save(args.png + "/lighthouse_beamcheck.png")
