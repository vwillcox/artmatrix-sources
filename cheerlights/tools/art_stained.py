"""The stained-glass scene's art: turns the renders of tools/stained3d.py (in art3d/stained)
into the board's files.

    uv run --with pillow --with numpy python tools/art_stained.py [--png previews/art]

Writes
  cheerlights/stained.bin       the backdrop: the chapel by a dim cold light, and most of the
                                candles' light (in the dusty air) as its light plane
  cheerlights/stained_data.bin  the shafts' map for the dust motes (a byte a pixel: the pane
                                whose shaft is strongest there << 4 | how strong, 0..15); then
                                each pane's light as runs (below): its glass, its shaft
                                through the dust and the patch it throws on the floor or the
                                pillar; then the rest of the candles' light, for their flicker
  cheerlights/stainedart.py     where each of those is, the order the panes fill in, the
                                flames, and the box the motes drift in

Runs: for each row of a sprite, its first column, how many pixels, then their strengths
0..255. A shaft crosses its box on a slant, so this keeps only the pixels it covers.
"""
import argparse
import os
import random
import sys

import numpy as np
from PIL import Image, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art3d as A  # noqa: E402

SCENE = "stained"
CANDLE_GAIN = 2.2  # the candles' light plane (see art3d.linear)
CANDLE_SHARE = 0.78  # how much of it is in the backdrop; the flicker adds up to the rest and more
FLICK_SHARE = 0.4
FLOOR = 0.004  # linear light below this in a pane's render is the room's bounce: left out
SHAFT = 40.0  # how fast a pane's light (linear) climbs to CAP: lifts the faint shafts
CAP = 172.0  # the shafts and patches stay below the glass's own strength
FAINT = 8  # sprite pixels below this are left out: too faint to see, and each costs


def lin(img):
    # a render as linear light (0..1), averaged down to 128 x 128
    a = (np.asarray(img.convert("L"), dtype=np.float64) / 255.0) ** 2.2
    k = a.shape[0] // 128
    return a.reshape(128, k, 128, k).mean(axis=(1, 3))


def cover(ids, colour):
    # how much of each board pixel (0..1) is the id colour
    a = np.asarray(ids.convert("RGB"), dtype=np.int32)
    m = (np.abs(a - np.array(colour)).max(axis=2) <= 3).astype(np.float64)
    k = m.shape[0] // 128
    return m.reshape(128, k, 128, k).mean(axis=(1, 3))


def runs(plane):
    # a sprite as runs: (y0, h, bytes); None if nothing shows
    rows = [y for y in range(128) if plane[y].max() >= FAINT]
    if not rows:
        return None
    y0, y1 = rows[0], rows[-1] + 1
    out = bytearray()
    for y in range(y0, y1):
        xs = np.nonzero(plane[y] >= FAINT)[0]
        if len(xs) == 0:
            out += bytes((0, 0))
            continue
        x0, x1 = int(xs[0]), int(xs[-1]) + 1
        row = [int(v) if v >= FAINT else 0 for v in plane[y, x0:x1]]
        out += bytes((x0, x1 - x0)) + bytes(row)
    return y0, y1 - y0, bytes(out)


def pane(n, info, ids, others):
    # one pane's light: its glass from the id pass, normalised so its brightest pieces are
    # full; the rest (shaft and patch) lifted by a soft curve and capped
    L = lin(A.load(SCENE, "pane_%02d" % n))
    g = cover(ids, info["id"])
    rest = np.clip(L - FLOOR, 0, None)
    rest = CAP * (1.0 - np.exp(-rest * SHAFT))
    # bloom: the dusty air round the glass and the patches glows a little
    blur = np.asarray(Image.fromarray(np.uint8(np.clip(rest, 0, 255))).filter(ImageFilter.GaussianBlur(1.2)), dtype=np.float64)
    rest = np.maximum(rest, blur * 0.8)
    glass = L * (g > 0.5)
    top = np.percentile(glass[g > 0.5], 85) if (g > 0.5).any() else 1.0
    gv = (0.32 + 0.68 * np.clip(L / max(top, 1e-4), 0, 1)) * 255 * g  # its lead lines soft at this size
    plane = np.where(g > 0.05, np.maximum(gv, rest * (1 - g)), rest)
    plane[others > 0.3] = 0  # a pane's glow doesn't show over the glass of the others
    return np.clip(plane, 0, 255), rest * (g < 0.05)


def ring(centres, rng):
    # a shuffled order to fill the panes in, each new one well away from the last few
    best, score = None, -1
    for _ in range(4000):
        order = list(range(len(centres)))
        rng.shuffle(order)
        s = min(((centres[order[i]][0] - centres[order[i - j]][0]) ** 2 +
                 (centres[order[i]][1] - centres[order[i - j]][1]) ** 2) ** 0.5 / j
                for i in range(len(order)) for j in (1, 2))
        if s > score:
            best, score = order, s
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", default=None, help="also save previews of the backdrop here")
    args = ap.parse_args()
    rng = random.Random(17)
    info = A.info(SCENE, "stained3d")
    ids = A.load(SCENE, "id")

    # the backdrop, and the candles' light split between it and the flicker
    pic = A.shrink(A.load(SCENE, "base", "RGB"))
    # darker away from the window and its light, as the eye sees a dim chapel
    yy, xx = np.mgrid[0:128, 0:128]
    d = np.hypot(xx - 64.0, (yy - 58.0) * 1.15)
    fall = 1.0 - 0.5 * np.clip((d - 34.0) / 60.0, 0, 1) ** 1.4
    pic = Image.fromarray(np.uint8(np.asarray(pic, dtype=np.float64) * fall[:, :, None]))
    candle = np.clip(lin(A.load(SCENE, "light")) * CANDLE_GAIN * 255, 0, 255)
    flames = [(int(round(x)), int(round(y))) for x, y in info["flames"]]
    light = Image.fromarray(np.uint8(np.clip(candle * CANDLE_SHARE, 0, 255)))
    A.backdrop(SCENE, pic, light, args.png)
    fx0 = max(0, min(x for x, _ in flames) - 9)
    fx1 = min(128, max(x for x, _ in flames) + 10)
    fy0 = max(0, min(y for _, y in flames) - 9)
    fy1 = min(128, max(y for _, y in flames) + 9)
    flick = np.zeros((128, 128))
    flick[fy0:fy1, fx0:fx1] = candle[fy0:fy1, fx0:fx1] * FLICK_SHARE

    # the panes
    panes, blobs, shafts = [], [], []
    glass = [cover(ids, p["id"]) for p in info["panes"]]
    for n, p in enumerate(info["panes"]):
        plane, shaft = pane(n, p, ids, sum(glass) - glass[n])
        y0, h, data = runs(plane)
        panes.append([y0, h, len(data)])
        blobs.append(data)
        shafts.append(shaft)
    st = np.stack(shafts)
    best = st.argmax(axis=0)
    total = np.clip(st.sum(axis=0), 0, 255)
    strength = np.clip(total * 15 / 110, 0, 15).astype(np.int32)
    strength[total < 10] = 0
    # not over the window itself: the motes are in the room
    win = cover(ids, (0, 0, 0)) < 0.98
    win = np.asarray(Image.fromarray(np.uint8(win * 255)).filter(ImageFilter.MaxFilter(5))) > 0
    strength[win] = 0
    mask = ((best << 4) | strength).astype(np.uint8)
    mask[strength == 0] = 0
    ys, xs = np.nonzero(strength)
    box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1 - int(xs.min()), int(ys.max()) + 1 - int(ys.min()))
    cy0, ch, cdata = runs(flick)

    at = 16384
    for p, data in zip(panes, blobs):
        p[2] = at
        at += len(data)
    size = A.write_bin(SCENE, mask.tobytes(), *blobs, cdata)
    order = ring([p["centre"] for p in info["panes"]], rng)
    A.write_data(SCENE, """
the stained-glass window, from tools/stained3d.py: in stained_data.bin, the shafts' map for
the motes (16384 bytes), then each pane's light as runs (y0, h, where its bytes start), then
the candles' flicker (the same); the order the panes fill in, as a ring; the candle flames;
the box the motes drift in (x, y, w, h); how many bytes stained_data.bin holds
""", PANES=tuple(tuple(p) for p in panes), CANDLE=(cy0, ch, at), ORDER=tuple(order), FLAMES=tuple(flames),
                 MOTES=box, DATA_BYTES=size)
    px = sum(len(b) for b in blobs)
    print("stained: %d panes, %d bytes of pane light (%d a pane), candles %d, data %d bytes" % (
        len(panes), px, px // len(panes), len(cdata), size))
    if args.png:
        # every pane lit at once in white, as a check
        acc = np.asarray(pic, dtype=np.float64)
        for p, data in zip(panes, blobs):
            y0, h, k = p[0], p[1], 0
            for y in range(y0, y0 + h):
                x, m = data[k], data[k + 1]
                k += 2
                acc[y, x:x + m] += np.array(list(data[k:k + m]))[:, None]
                k += m
        Image.fromarray(np.uint8(np.clip(acc, 0, 255))).save(os.path.join(args.png, "stained_white.png"))
        Image.fromarray(mask & 15).point(lambda v: v * 17).save(os.path.join(args.png, "stained_motes.png"))


if __name__ == "__main__":
    main()
