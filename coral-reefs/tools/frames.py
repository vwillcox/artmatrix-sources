"""Every frame of the named creatures, one row each, scaled up."""
import sys
from PIL import Image
from creatures import FISH, BIG, fish

SCALE = int(sys.argv[2])
rows = []
for name in sys.argv[3].split(","):
    if name in FISH:
        rows.append([fish(FISH[name], i, 4) for i in range(4)])
    else:
        fn, spec, n = BIG[name]
        rows.append([fn(spec, i, n) for i in range(n)])
cw = max(im.width for r in rows for im in r) + 2
ch = max(im.height for r in rows for im in r) + 2
cols = max(len(r) for r in rows)
sheet = Image.new("RGBA", (cols * cw, len(rows) * ch), (20, 95, 150, 255))
for j, r in enumerate(rows):
    for i, im in enumerate(r):
        sheet.alpha_composite(im, (i * cw + 1, j * ch + 1))
sheet = sheet.resize((sheet.width * SCALE, sheet.height * SCALE), Image.NEAREST)
sheet.save(sys.argv[1])
print(sheet.size)
