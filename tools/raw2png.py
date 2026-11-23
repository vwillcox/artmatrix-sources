"""Turns board screenshots (RGBA, 128x128, premultiplied) into PNGs, scaled up."""
import sys
from PIL import Image

scale = 4
for path in sys.argv[1:]:
    data = open(path, "rb").read()
    im = Image.frombytes("RGBA", (128, 128), data).convert("RGB")
    im = im.resize((128 * scale, 128 * scale), Image.NEAREST)
    im.save(path[:-4] + ".png")
    print(path[:-4] + ".png")
