"""Draws every design in starlane/hulls.py from two angles into previews/ships.png, with
a simple painter's algorithm, to check shapes, colours and face directions on the PC.

    uv run --with pillow python tools/preview_ships.py
"""

import math
import sys
from pathlib import Path

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "starlane"))
from hulls import HULLS  # noqa: E402

CELL = 160
LIGHT = (-0.4, 0.7, -0.6)
ln = math.sqrt(sum(c * c for c in LIGHT))
LIGHT = tuple(c / ln for c in LIGHT)


def rot(v, yaw, pitch):
    x, y, z = v
    c, s = math.cos(yaw), math.sin(yaw)
    x, z = c * x + s * z, -s * x + c * z
    c, s = math.cos(pitch), math.sin(pitch)
    y, z = c * y - s * z, s * y + c * z
    return x, y, z


def draw(img, ox, oy, hull, yaw, pitch):
    v = hull["v"]
    pts = [rot((v[i], v[i + 1], v[i + 2]), yaw, pitch) for i in range(0, len(v), 3)]
    scale = CELL * 0.36 / hull["r"]
    dist = hull["r"] * 4
    d = ImageDraw.Draw(img)
    faces = []
    for col, glow, nx, ny, nz, ids in hull["f"]:
        n = rot((nx, ny, nz), yaw, pitch)
        centre = [sum(pts[i][k] for i in ids) / len(ids) for k in range(3)]
        # camera at (0, 0, -dist) looking +z
        to_cam = (-centre[0], -centre[1], -dist - centre[2])
        if n[0] * to_cam[0] + n[1] * to_cam[1] + n[2] * to_cam[2] <= 0:
            continue
        lit = 1.0 if glow else 0.3 + 0.7 * max(0.0, n[0] * LIGHT[0] + n[1] * LIGHT[1] + n[2] * LIGHT[2])
        rgb = tuple(int(c * lit) for c in hull["p"][col])
        poly = []
        for i in ids:
            x, y, z = pts[i]
            f = dist / (dist + z)
            poly.append((ox + CELL / 2 + x * scale * f, oy + CELL / 2 - y * scale * f))
        faces.append((centre[2], poly, rgb))
    for _, poly, rgb in sorted(faces, key=lambda f: -f[0]):
        d.polygon(poly, fill=rgb, outline=tuple(min(255, c + 40) for c in rgb))


def main():
    names = list(HULLS)
    img = Image.new("RGB", (CELL * 4, CELL * len(names) // 2 + CELL), (8, 10, 18))
    d = ImageDraw.Draw(img)
    for k, name in enumerate(names):
        col, row = (k % 2) * 2, k // 2
        draw(img, col * CELL, row * CELL, HULLS[name], math.radians(140), math.radians(-25))
        draw(img, (col + 1) * CELL, row * CELL, HULLS[name], math.radians(-35), math.radians(30))
        d.text((col * CELL + 4, row * CELL + 4), name, fill=(200, 200, 200))
    out = HERE / "previews"
    out.mkdir(exist_ok=True)
    img.save(out / "ships.png")
    print("wrote", out / "ships.png")


if __name__ == "__main__":
    main()
