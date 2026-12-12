# Made by tools/art_skyline.py from the renders of tools/skyline3d.py. Don't edit.
# skyline, from tools/skyline3d.py: each lit crown's light as two sprites in skyline_data.bin,
# the crown and its reflection, each (x, y, w, h, where its bytes start), a byte a pixel; the
# boat (x, y, w, h, where, its waterline row), four bytes a pixel; the river's first row and
# the horizon; warning lights (x, y, its reflection's x, y); how many bytes the file holds

CROWNS = (((80, 26, 9, 12, 0), (82, 97, 8, 25, 108)), ((21, 28, 12, 13, 308), (20, 93, 12, 33, 464)), ((95, 27, 17, 18, 860), (97, 94, 9, 33, 1166)))
BOAT = (55, 69, 18, 8, 1463, 77)
WATER_Y = 72
HORIZON = 68
WARN = ((53, 8, 53, 136), (85, 25, 86, 118), (100, 25, 102, 117), (10, 26, 8, 116), (68, 37, 68, 104))
DATA_BYTES = 2039
