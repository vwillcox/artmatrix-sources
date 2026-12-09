"""Frame 0 of each creature (or of the named ones), in a grid, scaled up."""
import sys
from PIL import Image
from creatures import FISH, BIG, fish

SCALE = int(sys.argv[2]) if len(sys.argv) > 2 else 6
names = sys.argv[3].split(",") if len(sys.argv) > 3 else None
ims = []
for name, spec in FISH.items():
    if names is None or name in names:
        ims.append(fish(spec, 0, 4))
for name, (fn, spec, n) in BIG.items():
    if names is None or name in names:
        ims.append(fn(spec, 0, n))
cols = 6
cw = max(im.width for im in ims) + 3
ch = max(im.height for im in ims) + 3
rows = (len(ims) + cols - 1) // cols
sheet = Image.new("RGBA", (cols * cw, rows * ch), (20, 95, 150, 255))
for i, im in enumerate(ims):
    sheet.alpha_composite(im, ((i % cols) * cw + 1, (i // cols) * ch + 1))
sheet = sheet.resize((sheet.width * SCALE, sheet.height * SCALE), Image.NEAREST)
sheet.save(sys.argv[1])
print(sheet.size)
