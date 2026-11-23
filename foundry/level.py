# a compiled level (data/lvN.bin, made by tools/levels.py on a computer), read once:
# the grid, the things on it, the doors, the baked light and the visible sets. no drawing
import struct
from array import array

C = None  # cells.py, set by setup()

# the cell offsets around the camera, nearest first, as byte pairs (+32), out to the
# distance the robot can see; the board walks them to find the cells to draw
SPIRAL = None
VIEW = 10.4


def setup(cells):
    global C, SPIRAL
    C = cells
    pts = []
    r = int(VIEW) + 1
    for dj in range(-r, r + 1):
        for di in range(-r, r + 1):
            d = di * di + dj * dj
            if d <= VIEW * VIEW:
                pts.append((d, di, dj))
    pts.sort()
    SPIRAL = bytearray(len(pts) * 2)
    for k, (d, di, dj) in enumerate(pts):
        SPIRAL[k * 2] = di + 32
        SPIRAL[k * 2 + 1] = dj + 32


class Level:
    def __init__(self, path):
        with open(path, "rb") as f:
            data = f.read()
        self.data = data
        (magic, w, h, sx, sz, sdir, nents, npal, ndoors, nopen, nbytes, nbits,
         nlight) = struct.unpack_from("<4s8B2H2I", data, 0)
        if magic != b"FDY1":
            raise ValueError("not a level")
        npal = npal or 256
        self.w, self.h = w, h
        self.start = (sx, sz, sdir)
        mv = memoryview(data)
        o = 24
        self.grid = mv[o:o + w * h]
        o = pad(o + w * h)
        self.ents = [tuple(data[o + k * 4:o + k * 4 + 4]) for k in range(nents)]
        o = pad(o + nents * 4)
        self.doors = [(data[o + k * 2], data[o + k * 2 + 1]) for k in range(ndoors)]
        o = pad(o + ndoors * 2)
        self.pal = mv[o:o + npal * 6]
        self.npal = npal
        o = pad(o + npal * 6)
        self.cell_light = mv[o:o + nopen]
        o = pad(o + nopen)
        self.light = mv[o:o + nlight]
        o = pad(o + nlight)
        self.bits = mv[o:o + nbits]
        self.nbytes = nbytes
        self.cw = (w + 1) // 2
        # the open cells in order, and each grid cell's place among them
        self.opens = array("H", [0] * nopen)
        self.oidx = array("H", [0xFFFF] * (w * h))
        k = 0
        grid = self.grid
        for c in range(w * h):
            if grid[c] >> 4:
                self.opens[k] = c
                self.oidx[c] = k
                k += 1
        self.nopen = nopen

    def block_of(self, i, j):
        # where this cell's 2 x 2 block's visible set starts in bits
        return ((j >> 1) * self.cw + (i >> 1)) * self.nbytes

    def colours(self, glow):
        # the light palette as packed vertex colours (r | g << 8 | b << 16), the glow
        # part scaled by the brightness setting
        out = array("I", [0] * self.npal)
        p = self.pal
        g = int(glow * 256)
        for k in range(self.npal):
            b = k * 6
            r = p[b] + ((p[b + 3] * g) >> 8)
            gg = p[b + 1] + ((p[b + 4] * g) >> 8)
            bl = p[b + 2] + ((p[b + 5] * g) >> 8)
            out[k] = (r if r < 255 else 255) | ((gg if gg < 255 else 255) << 8) | ((bl if bl < 255 else 255) << 16)
        return out


def pad(o):
    return (o + 3) & ~3
