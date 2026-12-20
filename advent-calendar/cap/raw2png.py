"""Turns frames saved on the board (RGBA, 128 x 128) into PNGs beside them, and puts them side
by side in cap/out/sheet.png (2x).

    uv run --with pillow python cap/raw2png.py cap/out/*.raw
"""
import os
import sys

from PIL import Image

ims = []
for path in sys.argv[1:]:
    im = Image.frombytes("RGBA", (128, 128), open(path, "rb").read()).convert("RGB")
    im.save(os.path.splitext(path)[0] + ".png")
    ims.append(im)
if ims:
    sheet = Image.new("RGB", (len(ims) * 132 - 4, 128), (40, 40, 40))
    for i, im in enumerate(ims):
        sheet.paste(im, (i * 132, 0))
    out = os.path.join(os.path.dirname(sys.argv[1]), "sheet.png")
    sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST).save(out)
    print("wrote", out)
