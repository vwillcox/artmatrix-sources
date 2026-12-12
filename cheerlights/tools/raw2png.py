"""Turns a raw RGBA8888 screenshot from the board (cap/out/*.raw) into a PNG.

    uv run --with pillow python tools/raw2png.py cap/out/shot_0.raw [scale]
"""
import sys

from PIL import Image

path = sys.argv[1]
scale = int(sys.argv[2]) if len(sys.argv) > 2 else 1
im = Image.frombytes("RGBA", (128, 128), open(path, "rb").read()).convert("RGB")
im.resize((128 * scale, 128 * scale), Image.NEAREST).save(path.rsplit(".", 1)[0] + ".png")
