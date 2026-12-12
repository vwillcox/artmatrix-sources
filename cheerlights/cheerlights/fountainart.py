# Made by tools/art_fountain.py from the renders of tools/fountain3d.py. Don't edit.
# the fountain, from tools/fountain3d.py. MAT turns a point (x, y, z in 1/256 of a unit) into
# the camera's right, up and distance (each row: three factors and an offset, then >> 12);
# the board pixel is 64 + FU * right / distance (in 1/256 px), and the depth byte to test
# against fountain_data.bin's ((distance - DN) * QM) >> 16. The fountain's levels (Z) and
# radii (R) in 1/256 of a unit; the jets round the basin; NWATER lit water pixels.

MAT = (4096, 0, 0, 0, 0, 408, 4076, -2086744, 0, 4076, -408, 9692927)
FU = 45511
DN = 1280
QM = 6400
ZW = 133
Z_RIM = 179
R_IN = 520
R_OUT = 614
R_LB = 238
Z_LB = 430
Z_LB_RIM = 445
R_UB = 131
Z_UB = 640
Z_UB_RIM = 653
Z_TOP = 742
R_COL = 159
JETS = ((378, 157, 159), (157, 378, 159), (-157, 378, 159), (-378, 157, 159), (-378, -157, 159), (-157, -378, 159), (157, -378, 159), (378, -157, 159))
NWATER = 872
