"""Puts PNG frames side by side, COLS to a row: sheet.py OUT COLS A.png B.png ..."""
import sys
from PIL import Image
ims = [Image.open(p) for p in sys.argv[3:]]
cols = int(sys.argv[2])
w, h = ims[0].size
rows = (len(ims) + cols - 1) // cols
s = Image.new("RGB", (cols * (w + 6), rows * (h + 6)), "black")
for i, im in enumerate(ims):
    s.paste(im, ((i % cols) * (w + 6), (i // cols) * (h + 6)))
s.save(sys.argv[1])
