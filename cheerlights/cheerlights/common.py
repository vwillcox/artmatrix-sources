# What the scenes share: big buffers made once (the heap is slow PSRAM, so nothing this
# size is made while running), the backdrop pictures and soft-light sprites.
#
# A backdrop file (made on a PC by tools/make_art.py) holds a 256-colour palette as
# framebuffer words, then a palette index for each pixel, then a light plane: how
# strongly each pixel takes on the CheerLights colour.
import io
import math

try:
    import deflate
except ImportError:  # on a PC, where the files are never packed
    deflate = None

DIR = __name__.rsplit("/", 1)[0]
K = __import__(DIR + "/kern")

BG = bytearray(65536)  # the backdrop in the colour, as framebuffer words
WORK = bytearray(65536)  # a scene's own (trails, the lava's field, the fire's heat)
PREV = bytearray(65536)  # the frame before a change of scene, faded out over the new one
IDX = bytearray(16384)
LIGHT = bytearray(16384)
PAL = bytearray(1024)

art = None  # the backdrop loaded now
lit = None  # and the colour it was last drawn in


MAGIC = b"CLZ1"  # a data file the build packed: these 4 bytes, then a zlib stream


class _Packed:
    # reads a packed file the way the plain one reads: readinto always fills the buffer.
    # deflate reads its input a byte at a time, so it reads from memory, not the file
    def __init__(self, data):
        self.f = io.BytesIO(data)
        self.z = deflate.DeflateIO(self.f, deflate.ZLIB)

    def readinto(self, buf):
        mv = memoryview(buf)
        n = 0
        while n < len(mv):
            k = self.z.readinto(mv[n:])
            if not k:
                break
            n += k
        return n

    def read(self, n):
        b = bytearray(n)
        return bytes(b[:self.readinto(b)])

    def close(self):
        self.z.close()
        self.f.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()


def open_bin(path):
    # a scene's data file, plain or packed by tools/pack.py (the board's storage is tight)
    f = open(path, "rb")
    if f.read(4) == MAGIC:
        data = f.read()
        f.close()
        return _Packed(data)
    f.seek(0)
    return f


def backdrop(name, rgb):
    # BG as the named backdrop in the colour rgb, loading or redrawing only if needed
    global art, lit
    if art != name:
        with open_bin(DIR + "/" + name + ".bin") as f:
            f.readinto(PAL)
            f.readinto(IDX)
            f.readinto(LIGHT)
        art = name
        lit = None
    if lit != rgb:
        K.compose(BG, PAL, IDX, LIGHT, rgb[0], rgb[1], rgb[2])
        lit = rgb


_sprites = {}


def soft(radius, power=2.0, peak=255):
    # a round light radius px across each way from its centre: strength falls from peak at
    # the middle to 0 at the edge as (1 - d / r) ** power. Made once, then kept.
    key = (radius, power, peak)
    spr = _sprites.get(key)
    if spr is None:
        size = 2 * radius + 1
        spr = bytearray(size * size)
        for y in range(size):
            dy = y - radius
            for x in range(size):
                dx = x - radius
                d = math.sqrt(dx * dx + dy * dy) / (radius + 0.5)
                if d < 1:
                    spr[y * size + x] = int(peak * (1 - d) ** power)
        _sprites[key] = spr
    return spr


def word(rgb, k=256):
    # a colour as a framebuffer word, scaled by k/256
    return ((rgb[0] * k >> 8) | ((rgb[1] * k >> 8) << 8) | ((rgb[2] * k >> 8) << 16)) - 16777216


def scale(rgb, k):
    return (rgb[0] * k >> 8, rgb[1] * k >> 8, rgb[2] * k >> 8)


def lighten(rgb, k):
    # towards white by k/256
    return (rgb[0] + ((255 - rgb[0]) * k >> 8), rgb[1] + ((255 - rgb[1]) * k >> 8), rgb[2] + ((255 - rgb[2]) * k >> 8))


def blend(a, b, k):
    # a to b by k/256
    return (a[0] + ((b[0] - a[0]) * k >> 8), a[1] + ((b[1] - a[1]) * k >> 8), a[2] + ((b[2] - a[2]) * k >> 8))


def frame_words(buf):
    return memoryview(buf)
