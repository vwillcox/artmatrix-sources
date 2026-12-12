# Made by tools/art_street.py from the renders of tools/street3d.py. Don't edit.
# street, from tools/street3d.py: each window's light as a sprite in street_data.bin (x, y, w, h,
# where its bytes start), one byte a pixel; the order the windows light in, as a ring; the
# lamps' lanterns; how many bytes street_data.bin holds

WINDOWS = ((15, 72, 25, 35, 0), (5, 55, 13, 16, 875), (21, 54, 16, 17, 1083), (9, 31, 20, 17, 1355), (36, 70, 24, 34, 1695), (57, 54, 10, 14, 2511), (48, 54, 11, 15, 2651), (39, 54, 11, 15, 2816), (74, 67, 22, 31, 2981), (68, 53, 11, 15, 3663), (79, 53, 11, 14, 3828), (69, 32, 18, 16, 3982), (89, 66, 22, 30, 4270), (105, 52, 9, 13, 4930), (95, 52, 10, 14, 5047), (94, 33, 16, 15, 5187))
ORDER = (13, 8, 9, 0, 2, 12, 11, 4, 14, 10, 6, 1, 15, 5, 7, 3)
LAMPS = ((38, 69), (92, 66))
DATA_BYTES = 5427
