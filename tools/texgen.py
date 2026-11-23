"""Paints Foundry's wall and floor textures: sixteen 32 x 32 tiles in one 128 x 128 atlas,
procedurally, then keeps them as one byte a texel and a palette in foundry/data/tex.bin
(the board turns them back into an RGBA image). Walls are painted 32 x 48 and squeezed
to 32 x 32, because a wall is half as tall again as it is wide. Also writes
previews/textures.png.

    uv run --with numpy --with pillow python tools/texgen.py
"""
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "foundry"))
import cells as C  # noqa: E402

RNG = np.random.default_rng(7)


def noise(w, h, cells, octaves=3, seed=0):
    # tileable value noise in 0..1
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w))
    amp, total = 1.0, 0.0
    for o in range(octaves):
        cx, cy = cells * (2 ** o), cells * (2 ** o)
        g = rng.random((cy, cx))
        ys = np.arange(h) * cy / h
        xs = np.arange(w) * cx / w
        y0 = np.floor(ys).astype(int)
        x0 = np.floor(xs).astype(int)
        fy = (ys - y0)[:, None]
        fx = (xs - x0)[None, :]
        fy = fy * fy * (3 - 2 * fy)
        fx = fx * fx * (3 - 2 * fx)
        y1 = (y0 + 1) % cy
        x1 = (x0 + 1) % cx
        a = g[y0][:, x0]
        b = g[y0][:, x1]
        c = g[y1][:, x0]
        d = g[y1][:, x1]
        out += amp * ((a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy)
        total += amp
        amp *= 0.5
    return out / total


def tint(n, lo, hi):
    lo = np.array(lo, float)
    hi = np.array(hi, float)
    return lo + (hi - lo) * n[..., None]


def rivet(img, x, y, base):
    h, w = img.shape[:2]
    for dx, dy, k in ((0, 0, 1.5), (1, 0, 1.15), (0, 1, 1.1), (1, 1, 0.75), (2, 1, 0.45), (1, 2, 0.45), (2, 2, 0.3)):
        if 0 <= y + dy < h and 0 <= x + dx < w:
            img[y + dy, x + dx] = np.array(base, float) * k


def seam_h(img, y, dark=0.45, light=1.25):
    img[y] *= dark
    if y + 1 < img.shape[0]:
        img[y + 1] *= light


def seam_v(img, x, dark=0.45, light=1.25):
    img[:, x] *= dark
    if x + 1 < img.shape[1]:
        img[:, x + 1] *= light


def steel(seed=1):
    w, h = 32, 48
    n = noise(w, h, 4, 3, seed)
    img = tint(n, (70, 78, 92), (118, 128, 146))
    img *= (0.85 + 0.3 * noise(w, h, 16, 2, seed + 9))[..., None]
    seam_h(img, 23)
    seam_h(img, 47, 0.5, 1.0)
    seam_v(img, 0, 0.5, 1.2)
    seam_v(img, 31, 0.5, 1.0)
    for y in (3, 19, 27, 43):
        for x in (3, 15, 27):
            rivet(img, x, y, (170, 178, 190))
    # grime towards the floor
    img *= np.linspace(1.08, 0.72, h)[:, None, None]
    return img


def rust(seed=2):
    w, h = 32, 48
    base = steel(seed + 10)
    r = noise(w, h, 3, 4, seed)
    mask = np.clip((r - 0.42) * 4, 0, 1)
    streak = noise(w, 6, 8, 2, seed + 3)
    streak = np.repeat(streak, 8, 0)[:h]
    mask = np.clip(mask + 0.5 * np.clip(streak - 0.55, 0, 1) * 3, 0, 1)
    rcol = tint(noise(w, h, 8, 3, seed + 5), (96, 44, 22), (176, 92, 42))
    img = base * (1 - mask[..., None]) + rcol * mask[..., None]
    return img


def pipes(seed=3):
    w, h = 32, 48
    img = tint(noise(w, h, 4, 2, seed), (28, 30, 36), (46, 50, 58))
    for x0, pw, col in ((1, 8, (120, 128, 140)), (11, 6, (150, 96, 60)), (19, 10, (110, 120, 136)), (30, 2, (80, 86, 96))):
        for x in range(x0, min(w, x0 + pw)):
            t = (x - x0 + 0.5) / pw
            shade = 0.35 + 0.9 * np.sin(t * np.pi) ** 0.7 + (0.25 if 0.25 < t < 0.4 else 0)
            img[:, x] = np.array(col) * shade
    for y in (8, 30):
        img[y:y + 3, :] = np.array((70, 74, 82))
        img[y, :] *= 1.4
        img[y + 2, :] *= 0.6
    # a valve wheel
    cy, cx, rr = 19, 23, 4.2
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.hypot(yy - cy, xx - cx)
    ring = (np.abs(d - rr) < 0.9) | ((d < rr) & ((np.abs(yy - cy) < 0.6) | (np.abs(xx - cx) < 0.6)))
    img[ring] = (190, 40, 30)
    img *= np.linspace(1.05, 0.8, h)[:, None, None]
    return img


def brick(seed=4, soot=True):
    w, h = 32, 48
    n = noise(w, h, 8, 2, seed)
    img = tint(n, (92, 34, 24), (138, 58, 36))
    mortar = (24, 20, 20)
    for row in range(0, h, 8):
        img[row] = mortar
        off = 0 if (row // 8) % 2 == 0 else 8
        for x in range(off, w, 16):
            img[row:row + 8, x] = mortar
    for row in range(0, h, 8):
        for x in range(0, w, 16):
            img[row + 1:row + 8, x:x + 15] *= 0.85 + 0.3 * RNG.random()
    if soot:
        img *= np.linspace(0.45, 1.0, h)[:, None, None]
    return img


def frame(seed=5):
    w, h = 32, 48
    img = steel(seed + 20) * 0.85
    # a girder up the middle
    img[:, 9:23] = tint(noise(14, h, 2, 2, seed), (84, 90, 104), (110, 118, 134))
    img[:, 9] *= 1.5
    img[:, 22] *= 0.5
    img[:, 12:20] *= 0.8
    # hazard stripes
    yy, xx = np.mgrid[0:h, 0:w]
    stripe = ((xx + yy) // 4) % 2 == 0
    band = (yy >= 36) | (yy < 5)
    img[band & stripe] = (230, 180, 20)
    img[band & ~stripe] = (22, 20, 18)
    return img


def panel(seed=6):
    w, h = 32, 48
    img = tint(noise(w, h, 4, 2, seed), (40, 44, 52), (60, 66, 76))
    seam_v(img, 0)
    seam_h(img, 47, 0.5, 1.0)
    # a dark screen with a trace
    img[6:20, 4:28] = (8, 28, 34)
    xs = np.arange(4, 28)
    ys = (13 + 4 * np.sin(xs * 0.7)).astype(int)
    img[ys, xs] = (60, 230, 255)
    img[6, 4:28] *= 3
    # rows of lights
    cols = [(40, 220, 255), (60, 255, 120), (255, 60, 40), (255, 200, 40)]
    for r, y in enumerate((25, 29, 33)):
        for k, x in enumerate(range(5, 28, 4)):
            c = cols[(r * 3 + k) % 4] if (r + k) % 3 else (30, 34, 40)
            img[y:y + 2, x:x + 2] = c
    for y in (40, 43):
        img[y, 4:28] = (90, 96, 106)
    return img


def furnace(seed=7):
    w, h = 32, 48
    img = brick(seed, soot=False) * 0.8
    yy, xx = np.mgrid[0:h, 0:w]
    # an arched mouth, glowing
    inside = (np.abs(xx - 15.5) < 10) & (yy > 18) & (yy < 44)
    arch = ((xx - 15.5) ** 2 + (yy - 22) ** 2 < 100) & (yy <= 22)
    mouth = inside | arch
    heat = noise(w, h, 6, 3, seed + 1)
    fire = tint(np.clip(heat * 1.3 - 0.1, 0, 1), (200, 50, 0), (255, 235, 120))
    img[mouth] = fire[mouth]
    bars = mouth & ((xx % 5) == 2)
    img[bars] = (40, 20, 14)
    rim = (~mouth) & (np.abs(xx - 15.5) < 11.5) & (yy > 16) & (yy < 46) | ((((xx - 15.5) ** 2 + (yy - 22) ** 2) < 132) & ~mouth & (yy <= 22))
    img[rim] = img[rim] * 0.6 + np.array((150, 60, 20)) * 0.4
    return img


def vat(seed=8):
    w, h = 32, 48
    img = tint(noise(w, h, 3, 3, seed), (34, 34, 40), (62, 60, 66))
    for y in (6, 20, 34):
        img[y:y + 2] = (90, 92, 100)
        img[y + 2] *= 0.5
        for x in (4, 12, 20, 28):
            rivet(img, x, y, (140, 140, 150))
    # a molten seam dripping down
    xs = 18 + (2 * np.sin(np.arange(h) * 0.4)).astype(int)
    for y in range(h):
        x = xs[y]
        k = 0.55 + 0.45 * np.sin(y * 0.9) ** 2
        img[y, x] = np.array((255, 150, 30)) * k
        img[y, x + 1] = np.array((200, 70, 10)) * k
    img[40:44, 15:23] = (255, 200, 80)
    return img


def plate(seed=9):
    w, h = 32, 32
    img = tint(noise(w, h, 4, 3, seed), (74, 78, 86), (108, 112, 122))
    yy, xx = np.mgrid[0:h, 0:w]
    tread = (((xx + yy) % 8 == 0) & (yy % 8 < 4)) | (((xx - yy) % 8 == 0) & (yy % 8 >= 4))
    img[tread] *= 1.45
    seam_h(img, 0, 0.4, 1.0)
    seam_v(img, 0, 0.4, 1.0)
    seam_h(img, 16, 0.6, 1.2)
    return img


def grate(seed=10):
    w, h = 32, 32
    img = np.zeros((h, w, 3)) + (10, 10, 12)
    yy, xx = np.mgrid[0:h, 0:w]
    bars = (xx % 4 == 0) | (yy % 8 == 0)
    img[bars] = tint(noise(w, h, 4, 2, seed), (80, 84, 92), (120, 124, 134))[bars]
    img[(xx % 4 == 1) & ~bars] = (40, 42, 46)
    seam_h(img, 0, 0.4, 1.0)
    return img


def conveyor(seed=11):
    w, h = 32, 32
    img = tint(noise(w, h, 8, 2, seed), (26, 26, 30), (40, 40, 46))
    yy, xx = np.mgrid[0:h, 0:w]
    # chevrons pointing up (towards v = 0), repeating every 8 rows so it can scroll
    chev = ((yy + np.abs(xx - 15.5) * 0.6).astype(int) % 8) < 2
    belt = (xx >= 4) & (xx < 28)
    img[chev & belt] = (150, 140, 60)
    img[(~belt)] = (70, 74, 84)
    img[:, 3] = (20, 20, 22)
    img[:, 28] = (20, 20, 22)
    for y in range(0, h, 4):
        img[y, 0:3] = (130, 134, 146)
        img[y, 29:32] = (130, 134, 146)
    return img


def lava(seed=12):
    w, h = 32, 32
    n = noise(w, h, 4, 3, seed)
    m = noise(w, h, 8, 2, seed + 1)
    t = np.clip(0.55 * n + 0.45 * m, 0, 1)
    t = (t - t.min()) / (t.max() - t.min())
    stops = np.array([[150, 24, 0], [230, 70, 0], [255, 140, 10], [255, 210, 60], [255, 250, 190]], float)
    k = t * (len(stops) - 1)
    i = np.clip(k.astype(int), 0, len(stops) - 2)
    f = (k - i)[..., None]
    img = stops[i] * (1 - f) + stops[i + 1] * f
    # dark crust floating on it
    crust = noise(w, h, 3, 2, seed + 5) > 0.66
    img[crust] *= 0.45
    return img


def lip(seed=13):
    w, h = 32, 32
    img = tint(noise(w, h, 6, 3, seed), (30, 22, 20), (60, 44, 36))
    cr = noise(w, h, 5, 3, seed + 2)
    crack = np.abs(cr - 0.5) < 0.04
    img[crack] = (255, 120, 20)
    yy = np.arange(h)[:, None]
    img += np.clip((yy - 20) / 12.0, 0, 1)[..., None] * np.array((120, 40, 0))
    return img


def door(seed=14):
    w, h = 32, 48
    img = tint(noise(w, h, 4, 2, seed), (150, 154, 164), (190, 194, 204))
    seam_v(img, 0, 0.4, 1.2)
    seam_v(img, 31, 0.4, 1.0)
    for y in (4, 22, 40):
        img[y:y + 2, 3:29] *= 0.7
    # the light strip that shows the door's colour (tinted on the board)
    img[27:31, 3:29] = (255, 255, 255)
    img[26, 3:29] *= 0.5
    img[31, 3:29] *= 0.5
    yy, xx = np.mgrid[0:h, 0:w]
    stripe = ((xx + yy) // 4) % 2 == 0
    band = (yy >= 43)
    img[band & stripe] = (235, 185, 30)
    img[band & ~stripe] = (30, 28, 26)
    for y in (10, 16, 34):
        for x in (5, 26):
            rivet(img, x, y, (220, 224, 230))
    return img


def exitpad(seed=15):
    w, h = 32, 32
    img = np.zeros((h, w, 3)) + (12, 20, 16)
    yy, xx = np.mgrid[0:h, 0:w]
    d = np.maximum(np.abs(xx - 15.5), np.abs(yy - 15.5))
    rings = (d.astype(int) % 5 == 1) & (d < 15)
    img[rings] = (60, 255, 140)
    img[(d.astype(int) % 5 == 2) & (d < 15)] = (20, 120, 60)
    img[d >= 15] = (80, 86, 96)
    img[(d < 3)] = (200, 255, 220)
    return img


def dark(seed=16):
    w, h = 32, 32
    return tint(noise(w, h, 4, 2, seed), (30, 32, 38), (44, 46, 54))


TILES = {C.T_STEEL: steel, C.T_RUST: rust, C.T_PIPES: pipes, C.T_BRICK: brick, C.T_FRAME: frame,
         C.T_PANEL: panel, C.T_FURNACE: furnace, C.T_VAT: vat, C.T_PLATE: plate, C.T_GRATE: grate,
         C.T_CONV: conveyor, C.T_LAVA: lava, C.T_LIP: lip, C.T_DOOR: door, C.T_EXIT: exitpad, C.T_DARK: dark}


def squeeze(img):
    # 32 x 48 to 32 x 32, nearest rows
    if img.shape[0] == 32:
        return img
    rows = (np.arange(32) * img.shape[0] / 32 + 0.5).astype(int)
    return img[rows]


def palettise(rgba, n=256):
    # one palette for the whole picture; alpha 0 texels get index 0 (transparent)
    rgb = Image.fromarray(rgba[..., :3])
    q = rgb.quantize(colors=n - 1, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    idx = np.asarray(q, np.uint8).astype(int) + 1
    pal = np.array(q.getpalette()[:(n - 1) * 3], np.uint8).reshape(-1, 3)
    full = np.zeros((n, 4), np.uint8)
    full[1:1 + len(pal), :3] = pal
    full[1:, 3] = 255
    idx[rgba[..., 3] < 128] = 0
    return full, idx.astype(np.uint8)


def write_bin(path, full, idx):
    h, w = idx.shape
    blob = struct.pack("<4sHHH2x", b"FTX1", w, h, len(full)) + full.tobytes() + idx.tobytes()
    path.write_bytes(blob)
    return len(blob)


def main():
    atlas = np.zeros((128, 128, 4), np.uint8)
    for t, fn in TILES.items():
        img = squeeze(fn())
        if t not in (C.T_LAVA, C.T_EXIT, C.T_FURNACE):
            img = img * 1.3
        img = np.clip(img, 0, 255).astype(np.uint8)
        x, y = (t & 3) * 32, (t >> 2) * 32
        atlas[y:y + 32, x:x + 32, :3] = img
        atlas[y:y + 32, x:x + 32, 3] = 255
    full, idx = palettise(atlas)
    n = write_bin(ROOT / "foundry" / "data" / "tex.bin", full, idx)
    back = full[idx]
    Image.fromarray(back[..., :3]).resize((512, 512), Image.NEAREST).save(ROOT / "previews" / "textures.png")
    err = np.abs(back[..., :3].astype(int) - atlas[..., :3].astype(int)).mean()
    print("tex.bin %d bytes, palette error %.1f" % (n, err))


if __name__ == "__main__":
    main()
