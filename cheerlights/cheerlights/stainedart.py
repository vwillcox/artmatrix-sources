# Made by tools/art_stained.py from the renders of tools/stained3d.py. Don't edit.
# the stained-glass window, from tools/stained3d.py: in stained_data.bin, the shafts' map for
# the motes (16384 bytes), then each pane's light as runs (y0, h, where its bytes start), then
# the candles' flicker (the same); the order the panes fill in, as a ring; the candle flames;
# the box the motes drift in (x, y, w, h); how many bytes stained_data.bin holds

PANES = ((57, 42, 16384), (50, 49, 16971), (42, 57, 17575), (35, 64, 18230), (25, 72, 18947), (57, 40, 19469), (50, 47, 20044), (42, 55, 20647), (34, 58, 21293), (26, 59, 21908), (11, 65, 22390), (13, 84, 22635), (18, 66, 22942), (14, 60, 23365))
CANDLE = (81, 28, 23695)
ORDER = (10, 13, 1, 8, 12, 11, 2, 9, 5, 7, 4, 0, 6, 3)
FLAMES = ((18, 99), (23, 100), (28, 95), (33, 97), (19, 91), (24, 93), (29, 90))
MOTES = (30, 19, 85, 80)
DATA_BYTES = 24690
