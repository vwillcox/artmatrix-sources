# Made by tools/art_forest.py from the renders of tools/forest3d.py. Don't edit.
# the glowing forest: N pixels the mushrooms light (their indexes are PIX in forest_data.bin,
# cluster by cluster: cluster c's from START[c] to START[c + 1]), where each mushroom
# cluster is on screen, and the depth bytes (see DEPTH in forest_data.bin) between which
# fireflies fly, and nearer than which they are big.

N = 6344
START = (0, 2843, 3450, 3771, 4944, 5650, 5929, 6086, 6169, 6344)
CLUSTERS = ((26, 84), (56, 77), (71, 74), (112, 79), (90, 94), (83, 72), (35, 71), (24, 68), (120, 73))
B_NEAR = 76
B_FAR = 181
B_MID = 118
