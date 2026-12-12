"""The street scene's art: turns the renders of tools/street3d.py (in art3d/street) into the
board's files.

    uv run --with pillow python tools/art_street.py [--png previews/art]

Writes
  cheerlights/street.bin        the backdrop: the terrace by moonlight over a night sky with
                                stars, and the two lamps' light as its light plane
  cheerlights/street_data.bin   each window's light, one byte a pixel: its glass glowing and
                                what it spills on the frame, the sill, the wall and the snow
  cheerlights/streetart.py      where each window's light goes, the order the windows light
                                in, and where the lamps are
"""
import argparse
import os
import random
import sys

from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import art3d as A  # noqa: E402
import make_art as M  # noqa: E402

SCENE = "street"
LAMP_GAIN = 2.0  # the lamps' light plane, from the light render (see art3d.linear)
WIN_GAIN = 3.2  # a window's light: its glass is clipped to full, its spill stays faint
FAINT = 3  # sprite pixels below this are left out


def lin(img, gain):
    # a light render (any size) to linear light, then down to 128 x 128: averaging in linear
    # light keeps the glazing bars' share of a pane right
    full = img.convert("L").point(lambda v: min(255, int(255 * gain * (v / 255.0) ** 2.2 + 0.5)))
    return full.resize((128, 128), Image.BOX)


def bloom(plane, over, radius, k):
    # the snowy air round anything bright glows a little
    hot = plane.point(lambda v: v if v >= over else 0).filter(ImageFilter.GaussianBlur(radius))
    return ImageChops.add(plane, hot.point(lambda v: int(v * k)))


def backdrop(info, png, rng):
    base = A.load(SCENE, "base", "RGBA")
    R = base.width
    k = R / 128.0
    hz = info["horizon"]
    sky = Image.new("RGB", (R, R))
    d = ImageDraw.Draw(sky)
    for y in range(R):
        t = min(1.0, y / (hz * k))
        d.line([(0, y), (R, y)], fill=tuple(int(a + (b - a) * t) for a, b in zip((3, 4, 15), (24, 28, 58))))
    # far trees along the horizon, where the street opens out past the ends of the terrace
    x = -2.0
    while x < 130:
        h = rng.uniform(2.0, 6.0)
        w = h * rng.uniform(0.45, 0.6)
        d.polygon([((x - w) * k, (hz + 1) * k), (x * k, (hz - h) * k), ((x + w) * k, (hz + 1) * k)], fill=(9, 12, 26))
        x += rng.uniform(1.5, 4.0)
    pic = A.over(sky, base).resize((128, 128), Image.BOX)
    # the near road darker, so the eye goes to the houses
    px = pic.load()
    for y in range(94, 128):
        f = 1.0 - 0.38 * ((y - 94) / 34.0) ** 1.3
        for x in range(128):
            px[x, y] = tuple(int(c * f) for c in px[x, y])
    alpha = base.getchannel("A").resize((128, 128), Image.BOX)
    M.stars(pic, rng, 70, int(hz) - 4, avoid=lambda x, y: alpha.getpixel((x, y)) > 0)
    light = bloom(lin(A.load(SCENE, "light"), LAMP_GAIN), 200, 2.2, 0.7)
    A.backdrop(SCENE, pic, light, png)


def window(n, glass):
    # one window's light as a cropped sprite: (x0, y0, w, h, bytes). It fades out within an
    # oval round the glass, longer below, where the light falls on the snow, so it has no
    # edges and few pixels for the board to add.
    plane = bloom(lin(A.load(SCENE, "win_%02d" % n), WIN_GAIN), 140, 1.3, 0.45)
    gx0, gy0, gx1, gy1 = glass
    cx, cy = (gx0 + gx1) / 2, (gy0 + gy1) / 2
    hw, up, down = (gx1 - gx0) / 2 + 8, (gy1 - gy0) / 2 + 6, (gy1 - gy0) / 2 + 20
    mask = Image.new("L", (128, 128))
    m = mask.load()
    for y in range(128):
        dy = (y + 0.5 - cy) / (up if y + 0.5 < cy else down)
        for x in range(128):
            dx = (x + 0.5 - cx) / hw
            d = (dx * dx + dy * dy) ** 0.5
            m[x, y] = int(255 * min(1.0, max(0.0, (1.0 - d) / 0.5)))
    plane = ImageChops.multiply(plane, mask)
    box = plane.point(lambda v: 255 if v >= FAINT else 0).getbbox()
    x0, y0, x1, y1 = box
    spr = plane.crop(box).point(lambda v: v if v >= FAINT else 0)
    return x0, y0, x1 - x0, y1 - y0, spr.tobytes()


def ring(centres, rng):
    # a shuffled order to light the windows in, each new one well away from the last few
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
    rng = random.Random(31)
    info = A.info(SCENE, "street3d")
    backdrop(info, args.png, rng)
    wins, blobs, at = [], [], 0
    for n, w in enumerate(info["windows"]):
        x0, y0, w, h, data = window(n, w["box"])
        wins.append((x0, y0, w, h, at))
        blobs.append(data)
        at += len(data)
    size = A.write_bin(SCENE, *blobs)
    order = ring([w["centre"] for w in info["windows"]], rng)
    lamps = tuple((int(round(x)), int(round(y))) for x, y in info["lamps"])
    A.write_data(SCENE, """
street, from tools/street3d.py: each window's light as a sprite in street_data.bin (x, y, w, h,
where its bytes start), one byte a pixel; the order the windows light in, as a ring; the
lamps' lanterns; how many bytes street_data.bin holds
""", WINDOWS=tuple(wins), ORDER=tuple(order), LAMPS=lamps, DATA_BYTES=size)
    print("street: %d windows, %d bytes of light, %d pixels a frame with all lit" % (len(wins), size, size))


if __name__ == "__main__":
    main()
