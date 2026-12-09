# the shape of a level, shared by the PC level compiler (which bakes light onto these
# faces) and the board (which builds them into pico3d meshes): a grid of cells, one unit
# across, x east and z south, y up. no drawing here.
#
# a cell is one byte: its type in the high four bits, a variant in the low four
SOLID, FLOOR, LAVA, CONV, DOOR, EXIT = range(6)
WALL_H = 1.5  # walls rise into the dark above the eye
LAVA_Y = -0.22  # the molten channels run this far below the floor
DOOR_T = 0.1  # half the door's thickness
DIRS = ((1, 0), (0, 1), (-1, 0), (0, -1))  # east, south, west, north

# atlas tiles: 4 x 4 of 32 x 32 texels in one 128 x 128 texture
T_STEEL, T_RUST, T_PIPES, T_BRICK, T_FRAME, T_PANEL, T_FURNACE, T_VAT = range(8)
T_PLATE, T_GRATE, T_CONV, T_LAVA, T_LIP, T_DOOR, T_EXIT, T_DARK = range(8, 16)
WALL_TILES = (T_STEEL, T_RUST, T_PIPES, T_BRICK, T_FRAME, T_PANEL, T_FURNACE, T_VAT)
FLOOR_TILES = (T_PLATE, T_GRATE)
CONV_ROT = (1, 2, 3, 0)  # how far a conveyor's texture turns for each direction


def kind(v):
    return v >> 4


def passable(v):
    # floor-like cells the robot can stand on (doors when open: the game decides)
    k = v >> 4
    return k == FLOOR or k == CONV or k == EXIT or k == DOOR


def is_open(v):
    # anything with a floor to draw: not a wall
    return (v >> 4) != SOLID


def cell(grid, w, h, i, j):
    if i < 0 or j < 0 or i >= w or j >= h:
        return 0
    return grid[j * w + i]


def tile_uv(t):
    # the corners of a tile in the atlas, inset half a texel so nearest sampling never
    # bleeds into the next tile: u0, v0 (top left), u1, v1 (bottom right)
    tx = (t & 3) * 32
    ty = (t >> 2) * 32
    return (tx + 0.5) / 128, (ty + 0.5) / 128, (tx + 31.5) / 128, (ty + 31.5) / 128


def faces(grid, w, h, i, j):
    # the faces of open cell (i, j) in their fixed order: its floor, then a wall for each
    # solid neighbour (east, south, west, north), then for a molten channel the lip of
    # each floor beside it. each face: (tile, uv turn, 12 floats: the corners
    # bottom-left, bottom-right, top-right, top-left as seen from the front)
    v = grid[j * w + i]
    k = v >> 4
    out = []
    x0 = float(i)
    z0 = float(j)
    x1 = x0 + 1
    z1 = z0 + 1
    y = 0.0
    rot = 0
    if k == LAVA:
        y = LAVA_Y
        t = T_LAVA
    elif k == CONV:
        t = T_CONV
        rot = CONV_ROT[v & 3]
    elif k == EXIT:
        t = T_EXIT
    elif k == DOOR:
        t = T_PLATE
    else:
        t = FLOOR_TILES[v & 1]
    out.append((t, rot, (x0, y, z1, x1, y, z1, x1, y, z0, x0, y, z0)))
    for d in range(4):
        dx, dz = DIRS[d]
        n = cell(grid, w, h, i + dx, j + dz)
        if (n >> 4) == SOLID:
            t = T_FRAME if k == DOOR else WALL_TILES[n & 7]
            out.append((t, 0, vertical(i, j, d, y, WALL_H)))
    if k == LAVA:
        for d in range(4):
            dx, dz = DIRS[d]
            n = cell(grid, w, h, i + dx, j + dz)
            nk = n >> 4
            if nk != SOLID and nk != LAVA:
                out.append((T_LIP, 0, vertical(i, j, d, LAVA_Y, 0.0)))
    return out


def vertical(i, j, d, y0, y1):
    # the edge of cell (i, j) towards direction d, from y0 up to y1, facing into the cell
    dx, dz = DIRS[d]
    cx = i + 0.5 + dx * 0.5
    cz = j + 0.5 + dz * 0.5
    rx = -dz * 0.5  # half the viewer's right, looking towards the edge
    rz = dx * 0.5
    return (cx - rx, y0, cz - rz, cx + rx, y0, cz + rz, cx + rx, y1, cz + rz, cx - rx, y1, cz - rz)


def door_axis(grid, w, h, i, j):
    # 0 if the corridor through a door runs east-west, 1 if north-south
    e = cell(grid, w, h, i + 1, j) >> 4
    return 0 if e != SOLID else 1


def door_faces(axis, i, j, bottom):
    # a door: a slab across the corridor in the middle of its cell, raised to `bottom`.
    # its two broad faces (one towards each end of the corridor) and its underside
    cx = i + 0.5
    cz = j + 0.5
    t = DOOR_T
    top = WALL_H
    if axis == 0:
        # slab across x = cx, spanning z; faces look east and west
        east = (cx + t, bottom, cz + 0.5, cx + t, bottom, cz - 0.5, cx + t, top, cz - 0.5, cx + t, top, cz + 0.5)
        west = (cx - t, bottom, cz - 0.5, cx - t, bottom, cz + 0.5, cx - t, top, cz + 0.5, cx - t, top, cz - 0.5)
        under = (cx - t, bottom, cz - 0.5, cx + t, bottom, cz - 0.5, cx + t, bottom, cz + 0.5, cx - t, bottom, cz + 0.5)
        return east, west, under
    south = (cx - 0.5, bottom, cz + t, cx + 0.5, bottom, cz + t, cx + 0.5, top, cz + t, cx - 0.5, top, cz + t)
    north = (cx + 0.5, bottom, cz - t, cx - 0.5, bottom, cz - t, cx - 0.5, top, cz - t, cx + 0.5, top, cz - t)
    under = (cx - 0.5, bottom, cz - t, cx + 0.5, bottom, cz - t, cx + 0.5, bottom, cz + t, cx - 0.5, bottom, cz + t)
    return south, north, under
