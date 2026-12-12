"""The skyline's board files from tools/skyline3d.py's renders in art3d/skyline:

    uv run -q --with pillow python tools/art_skyline.py [--png previews/art]

cheerlights/skyline.bin       the backdrop: the city across the river by night, stars put in,
                              and the floodlit landmark (with its reflection) as the light plane
cheerlights/skyline_data.bin  each lit crown's light, one byte a pixel, as two sprites: the
                              crown with what it spills round it, and its reflection; then the
                              boat, four bytes a pixel (r, g, b premultiplied, cover)
cheerlights/skylineart.py     where those go, the river's first row, the horizon, the
                              warning lights and their reflections
"""
import argparse
import random

from PIL import Image, ImageChops, ImageFilter

import art3d as A

SCENE = "skyline"
LIGHT_GAIN = 2.6  # the landmark's floodlit faces (see art3d.linear)
CROWN_GAIN = 3.0
FAINT = 4  # crown sprite pixels below this are left out


def lin(img, gain):
    # a light render to linear light, then down to 128 x 128 (averaging in linear light)
    flat = Image.new("RGB", img.size)
    flat.paste(img.convert("RGB"), mask=img.getchannel("A") if img.mode == "RGBA" else None)
    full = flat.convert("L").point(lambda v: min(255, int(255 * gain * (v / 255.0) ** 2.2 + 0.5)))
    return full.resize((128, 128), Image.BOX)


def bloom(plane, over, radius, k):
    # the night air round anything bright glows a little
    hot = plane.point(lambda v: v if v >= over else 0).filter(ImageFilter.GaussianBlur(radius))
    return ImageChops.add(plane, hot.point(lambda v: int(v * k)))


def masks(ids):
    # per board pixel: how much is sky (transparent), river (blue), moon (yellow)
    R = ids.width
    k = R // 128
    p = ids.load()
    sky, water, moon = bytearray(16384), bytearray(16384), bytearray(16384)
    for y in range(128):
        for x in range(128):
            s = w = m = 0
            for yy in range(y * k, y * k + k):
                for xx in range(x * k, x * k + k):
                    r, g, b, a = p[xx, yy]
                    if a < 128:
                        s += 1
                    elif b > 200 and r < 60:
                        w += 1
                    elif r > 200 and g > 200:
                        m += 1
            n = k * k
            sky[y * 128 + x] = s * 255 // n
            water[y * 128 + x] = w * 255 // n
            moon[y * 128 + x] = m * 255 // n
    return sky, water, moon


def stars(pic, sky, moon, horizon, rng):
    # a pixel each, fainter and fewer down towards the city's glow, none near the moon
    px = pic.load()
    mx = [i % 128 for i in range(16384) if moon[i]]
    my = [i // 128 for i in range(16384) if moon[i]]
    cx, cy = (sum(mx) / len(mx), sum(my) / len(my)) if mx else (-99, -99)
    for _ in range(150):
        x, y = rng.randrange(128), rng.randrange(int(horizon) - 6)
        if sky[y * 128 + x] < 250 or (x - cx) ** 2 + (y - cy) ** 2 < 64:
            continue
        up = 1.0 - y / horizon
        if rng.random() > up * 1.3:
            continue
        v = int(rng.choice((40, 55, 70, 90, 120, 160)) * (0.35 + 0.65 * up))
        c = px[x, y]
        tint = rng.choice(((1.0, 1.0, 1.0), (0.85, 0.9, 1.0), (1.0, 0.95, 0.85)))
        px[x, y] = tuple(min(255, int(a + v * t)) for a, t in zip(c, tint))


def sprite(plane, x0, y0, x1, y1):
    # the part of a light plane in x0..x1-1, y0..y1-1, cropped: (x, y, w, h, bytes) or None
    x0, y0, x1, y1 = (max(0, min(128, int(round(v)))) for v in (x0, y0, x1, y1))
    part = Image.new("L", (128, 128))
    part.paste(plane.crop((x0, y0, x1, y1)), (x0, y0))
    part = part.point(lambda v: v if v >= FAINT else 0)
    box = part.getbbox()
    if not box:
        return None
    x0, y0, x1, y1 = box
    return x0, y0, x1 - x0, y1 - y0, part.crop(box).tobytes()


def boat(info):
    # the boat as premultiplied r, g, b and cover, shrunk to board pixels and cropped
    img = A.load(SCENE, "boat", "RGBA")
    R = img.width
    pre = Image.new("RGBA", img.size)
    src, dst = img.load(), pre.load()
    for y in range(R):
        for x in range(R):
            r, g, b, a = src[x, y]
            dst[x, y] = (r * a // 255, g * a // 255, b * a // 255, a)
    small = pre.resize((128, 128), Image.BOX)
    box = small.getchannel("A").point(lambda v: 255 if v > 6 else 0).getbbox()
    x0, y0, x1, y1 = box
    spr = small.crop(box)
    return (x0, y0, x1 - x0, y1 - y0, int(round(info["boat"]["water"]))), spr.tobytes()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--png", default=None, help="also save previews of the backdrop here")
    args = ap.parse_args()
    rng = random.Random(23)
    info = A.info(SCENE, "skyline3d")
    sky, water, moon = masks(A.load(SCENE, "id", "RGBA"))
    # the river's first row that is all water: the shimmer starts there
    y0 = next(y for y in range(128) if min(water[y * 128:(y + 1) * 128]) > 200)

    pic = A.shrink(A.load(SCENE, "base", "RGB"))
    stars(pic, sky, moon, info["horizon"], rng)
    plane = bloom(lin(A.load(SCENE, "light", "RGBA"), LIGHT_GAIN), 170, 1.8, 0.55)
    A.backdrop(SCENE, pic, plane, args.png)

    blobs, crowns, at = [], [], 0
    for k in range(3):
        p = bloom(lin(A.load(SCENE, "crown_%d" % k, "RGBA"), CROWN_GAIN), 140, 1.5, 0.6)
        pair = []
        kx0, kx1, ky = info["keys"][k + 1]  # the crown's columns, the top of its tower
        for box in ((kx0 - 7, ky - 24, kx1 + 7, min(y0, ky + 12)), (kx0 - 7, y0, kx1 + 7, 128)):
            s = sprite(p, *box)
            if s is None:
                pair.append((0, 0, 0, 0, 0))
                continue
            x, y, w, h, data = s
            pair.append((x, y, w, h, at))
            blobs.append(data)
            at += len(data)
        crowns.append(tuple(pair))
    bt, bdata = boat(info)
    bt = bt[:4] + (at,) + bt[4:]
    blobs.append(bdata)
    size = A.write_bin(SCENE, *blobs)
    warn = tuple(tuple(int(round(v)) for v in w) for w in info["warn"])
    A.write_data(SCENE, """
skyline, from tools/skyline3d.py: each lit crown's light as two sprites in skyline_data.bin,
the crown and its reflection, each (x, y, w, h, where its bytes start), a byte a pixel; the
boat (x, y, w, h, where, its waterline row), four bytes a pixel; the river's first row and
the horizon; warning lights (x, y, its reflection's x, y); how many bytes the file holds
""", CROWNS=tuple(crowns), BOAT=bt, WATER_Y=y0, HORIZON=int(round(info["horizon"])), WARN=warn, DATA_BYTES=size)
    print("skyline: river from row %d, %d bytes of sprites, crowns %s, boat %s" % (y0, size, crowns, bt))


if __name__ == "__main__":
    main()
