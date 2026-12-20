# Gingerbread Clock: the time piped in royal icing on a big gingerbread biscuit. No words
# on screen.
#
# Each minute a palette knife scrapes off the digit that is changing, pushing the icing
# along in a little ridge, and a piping bag glides in and pipes the new digit stroke by
# stroke, timed so the new icing starts as the minute turns. On the hour a fresh biscuit
# slides in, the whole time is piped onto it, and a gingerbread man runs in, jumps and
# throws a shower of sprinkles that stick where they land (until the next hour's biscuit).
#
# Drawing: the biscuit (a Blender render, a JPEG in art.bin) is decoded once into `bg`.
# `face` is the biscuit with the settled icing on it; each frame copies face to the screen
# and draws only what moves on top. Icing is put on by stamping a bead sprite along each
# digit's strokes (the piping font below), straight into face, a few beads a frame.
#
# Settings: 12/24 hour, icing colour, the CheerLights colour (polled over plain HTTP only
# while the clock is on screen, at most every 30 s, and only when nothing is being piped)
# and a demo that runs time fast.
import gc
import json
import random
import struct
import sys
import time

import micropython
import timezones
from plugin_config import plugin_config

NAME = "gingerbread_clock"
HERE = __name__

TINT_NAMES = ("white", "pink", "mint", "lemon", "sky", "lilac")
TINTS = {
    "white": None,
    "pink": (255, 120, 175),
    "mint": (100, 235, 160),
    "lemon": (255, 220, 70),
    "sky": (90, 170, 255),
    "lilac": (180, 130, 255),
}

cfg = plugin_config(NAME, {"hours": "24", "icing": "white", "cheer": "off", "demo": "off"})
twelve = cfg["hours"] == "12"
icing = cfg["icing"] if cfg["icing"] in TINTS else "white"
cheer = cfg["cheer"] == "on"
demo = cfg["demo"] == "on"

# where the digits go: the left edge of each cell's 16 x 34 stroke box (digit, digit,
# colon, digit, digit), and how far the beads can spread round it
BOX_X = (13, 38, 63, 73, 98)
BOX_Y = 47
CELL_W = (25, 25, 9, 25, 25)
CELL_Y = BOX_Y - 3
CELL_H = 41
KNIFE_SPEED = 0.07  # px a millisecond
PIPE_SPEED = 0.065  # beads (1 px apart) a millisecond
FEET = 121  # where the gingerbread man's feet are
RUN = (0, 1, 2, 1)

# --- glyphs: made by tools/font.py ---
GLYPHS = {
    '0': (b'\t\x00\n\x00\x0b\x00\x0c\x00\r\x01\x0e\x02\x0f\x03\x0f\x04\x10\x05\x10\x06\x10\x07\x10\x08\x11\t\x11\n\x11\x0b\x11\x0c\x11\r\x11\x0e\x11\x0f\x11\x10\x11\x11\x11\x12\x11\x13\x11\x14\x11\x15\x11\x16\x11\x17\x11\x18\x11\x19\x10\x1a\x10\x1b\x10\x1c\x10\x1d\x0f\x1e\x0f\x1f\x0e\x1f\x0e \r!\x0c!\x0b"\n"\t"\x08"\x07"\x06"\x05!\x05 \x04 \x03\x1f\x03\x1e\x02\x1d\x02\x1c\x02\x1b\x02\x1a\x01\x19\x01\x18\x01\x17\x01\x16\x01\x15\x01\x14\x01\x13\x01\x12\x01\x11\x01\x10\x01\x0f\x01\x0e\x01\r\x01\x0c\x01\x0b\x01\n\x01\t\x02\x08\x02\x07\x02\x06\x02\x05\x03\x04\x04\x03\x04\x02\x05\x01\x06\x01\x07\x00\x08\x00\t\x00\n\x00\x0b\x00',),
    '1': (b'\x03\x08\x04\x07\x05\x06\x06\x05\x07\x04\x08\x03\x08\x02\t\x02\n\x01\n\x02\n\x03\n\x04\n\x05\n\x06\n\x07\n\x08\n\t\n\n\n\x0b\n\x0c\n\r\n\x0e\n\x0f\n\x10\n\x11\n\x12\n\x13\n\x14\n\x15\n\x16\n\x17\n\x18\n\x19\n\x1a\n\x1b\n\x1c\n\x1d\n\x1e\n\x1f\n \n!\n"', b'\x04"\x05"\x06"\x07"\x08"\t"\n"\x0b"\x0c"\r"\x0e"\x0f"\x10"',),
    '2': (b'\x02\x07\x02\x06\x02\x05\x03\x04\x03\x03\x04\x03\x05\x02\x05\x01\x06\x01\x07\x01\x08\x01\t\x01\n\x01\x0b\x01\x0c\x01\r\x02\x0e\x02\x0f\x03\x0f\x04\x10\x05\x10\x06\x10\x07\x10\x08\x10\t\x10\n\x10\x0b\x0f\x0c\x0f\r\x0f\x0e\x0e\x0f\x0e\x10\r\x11\r\x12\x0c\x13\x0b\x14\n\x15\n\x16\t\x17\t\x18\x08\x18\x07\x19\x07\x1a\x06\x1b\x06\x1c\x05\x1c\x04\x1d\x04\x1e\x03\x1f\x03 \x02 \x02!\x02"\x03"\x04"\x05"\x06"\x07"\x08"\t"\n"\x0b"\x0c"\r"\x0e"\x0f"\x10"\x11"',),
    '3': (b'\x02\x05\x03\x04\x03\x03\x04\x02\x05\x02\x06\x01\x07\x01\x08\x01\t\x01\n\x01\x0b\x01\x0c\x01\x0c\x02\r\x02\x0e\x03\x0f\x04\x0f\x05\x0f\x06\x10\x07\x10\x08\x10\t\x10\n\x0f\x0b\x0f\x0c\x0e\x0c\x0e\r\r\x0e\x0c\x0e\x0b\x0f\n\x0f\t\x0f\x08\x0f\x07\x0f\x06\x0f\x07\x0f\x08\x10\t\x10\n\x10\x0b\x10\x0c\x10\x0c\x11\r\x11\x0e\x12\x0f\x12\x0f\x13\x10\x14\x10\x15\x11\x16\x11\x17\x11\x18\x11\x19\x11\x1a\x11\x1b\x10\x1c\x10\x1d\x10\x1e\x0f\x1e\x0e\x1f\x0e \r \x0c!\x0b!\n!\t"\x08"\x07!\x06!\x05!\x04 \x03\x1f\x02\x1e\x02\x1d\x01\x1c',),
    '4': (b'\x0c\x00\x0c\x01\x0b\x02\x0b\x03\n\x04\n\x05\t\x06\t\x07\t\x08\x08\t\x08\n\x07\n\x07\x0b\x07\x0c\x06\r\x06\x0e\x05\x0f\x05\x10\x04\x11\x04\x12\x04\x13\x03\x14\x02\x15\x02\x16\x02\x17\x03\x17\x04\x17\x05\x17\x06\x17\x07\x17\x08\x17\t\x17\n\x17\x0b\x17\x0c\x17\r\x17\x0e\x17\x0f\x17\x10\x17\x11\x17', b'\x0c\x00\x0c\x02\x0c\x04\x0c\x06\x0c\x08\x0c\n\x0c\x0c\x0c\x0e\x0c\x10\x0c\x12\x0c\x14\x0c\x16\x0c\x18\x0c\x1a\x0c\x1c\x0c\x1e\x0c \x0c"',),
    '5': (b'\x10\x00\x0f\x00\x0e\x00\r\x00\x0c\x00\x0b\x00\n\x00\t\x00\x08\x00\x07\x00\x06\x00\x05\x00\x04\x00\x03\x01\x03\x02\x03\x03\x03\x04\x03\x05\x03\x06\x03\x07\x03\x08\x03\t\x03\n\x03\x0b\x02\x0c\x02\r\x02\x0e\x03\x0e\x04\x0f\x05\x0f\x06\x0e\x07\x0e\x08\x0e\t\x0e\n\x0e\x0b\x0e\x0c\x0f\r\x0f\r\x10\x0e\x10\x0f\x11\x0f\x12\x10\x13\x10\x14\x11\x15\x11\x16\x11\x17\x11\x18\x11\x19\x11\x1a\x11\x1b\x10\x1b\x10\x1c\x0f\x1d\x0f\x1e\x0e\x1f\r\x1f\x0c \x0b!\n!\t!\x08!\x07!\x06!\x05 \x04 \x03\x1f\x03\x1e\x02\x1d',),
    '6': (b'\x0f\x02\x0e\x02\r\x02\x0c\x02\x0b\x02\n\x02\t\x02\x08\x03\x07\x03\x06\x04\x06\x05\x05\x06\x04\x07\x04\x08\x03\t\x03\n\x03\x0b\x02\x0c\x02\r\x02\x0e\x02\x0f\x02\x10\x01\x11\x01\x12\x01\x13\x01\x14\x01\x15\x01\x16\x01\x17\x01\x18\x01\x19\x01\x1a\x01\x1b\x02\x1c\x02\x1d\x02\x1e\x03\x1f\x04\x1f\x04 \x05!\x06!\x07"\x08"\t"\n"\x0b"\x0c!\r!\r \x0e \x0f\x1f\x0f\x1e\x10\x1d\x10\x1c\x10\x1b\x11\x1a\x11\x19\x11\x18\x11\x17\x11\x16\x10\x15\x0f\x14\x0f\x13\x0e\x12\x0e\x11\r\x11\x0c\x10\x0b\x10\n\x10\t\x10\x08\x10\x07\x10\x06\x10\x05\x11\x04\x11\x04\x12\x03\x13\x03\x14\x02\x14',),
    '7': (b'\x01\x00\x02\x00\x03\x00\x04\x00\x05\x00\x06\x00\x07\x00\x08\x00\t\x00\n\x00\x0b\x00\x0c\x00\r\x00\x0e\x00\x0f\x00\x10\x00\x11\x00\x10\x01\x10\x02\x10\x03\x0f\x04\x0f\x05\x0e\x06\x0e\x07\r\x08\r\t\x0c\n\x0c\x0b\x0b\x0c\x0b\r\x0b\x0e\n\x0f\n\x10\n\x11\n\x12\t\x13\t\x14\t\x15\t\x16\x08\x17\x08\x18\x08\x19\x08\x1a\x08\x1b\x07\x1c\x07\x1d\x07\x1e\x07\x1f\x07 \x07!\x07"',),
    '8': (b'\t\x01\n\x01\x0b\x01\x0c\x01\r\x02\x0e\x03\x0f\x04\x0f\x05\x0f\x06\x10\x07\x10\x08\x10\t\x10\n\x0f\x0b\x0f\x0c\x0f\r\x0e\r\r\x0e\r\x0f\x0c\x0f\x0b\x10\n\x10\t\x10\x08\x10\x07\x10\x06\x0f\x05\x0f\x04\x0e\x04\r\x03\r\x03\x0c\x03\x0b\x02\n\x02\t\x02\x08\x02\x07\x03\x06\x03\x05\x03\x04\x04\x03\x05\x02\x06\x01\x07\x01\x08\x01\t\x01', b'\t\x10\n\x10\x0b\x10\x0c\x11\r\x11\x0e\x12\x0f\x13\x10\x14\x10\x15\x10\x16\x11\x17\x11\x18\x11\x19\x11\x1a\x11\x1b\x11\x1c\x10\x1d\x10\x1e\x0f\x1e\x0f\x1f\x0e \r!\x0c!\x0b!\n"\t"\x08"\x07"\x06!\x05 \x04 \x03\x1f\x03\x1e\x02\x1d\x01\x1c\x01\x1b\x01\x1a\x01\x19\x01\x18\x01\x17\x02\x16\x02\x15\x02\x14\x03\x13\x04\x12\x05\x12\x05\x11\x06\x11\x07\x10\x08\x10\t\x10',),
    '9': (b'\x10\x0e\x0f\x0e\x0f\x0f\x0e\x10\x0e\x11\r\x11\x0c\x12\x0b\x12\n\x12\t\x12\x08\x12\x07\x12\x06\x12\x05\x11\x04\x11\x04\x10\x03\x0f\x03\x0e\x02\r\x01\x0c\x01\x0b\x01\n\x01\t\x01\x08\x02\x07\x02\x06\x02\x05\x03\x04\x03\x03\x04\x02\x05\x02\x05\x01\x06\x01\x07\x00\x08\x00\t\x00\n\x00\x0b\x00\x0c\x01\r\x01\x0e\x02\x0e\x03\x0f\x03\x10\x04\x10\x05\x10\x06\x11\x07\x11\x08\x11\t\x11\n\x11\x0b\x11\x0c\x11\r\x11\x0e\x11\x0f\x11\x10\x11\x11\x10\x12\x10\x13\x10\x14\x10\x15\x10\x16\x0f\x17\x0f\x18\x0f\x19\x0e\x1a\x0e\x1b\r\x1c\x0c\x1d\x0c\x1e\x0b\x1f\n\x1f\t \x08 \x07 \x06 \x05 \x04 \x03 ',),
    '-': (b'\x03\x11\x04\x11\x05\x11\x06\x11\x07\x11\x08\x11\t\x11\n\x11\x0b\x11\x0c\x11\r\x11\x0e\x11\x0f\x11',),
    ':': (b'\x02\x0b\x02\x0c\x01\x0c\x00\x0b\x00\n\x01\n\x02\n\x02\x0b', b'\x02\x18\x02\x19\x01\x19\x00\x18\x00\x17\x01\x17\x02\x17\x02\x18',),
}
# --- end of glyphs ---


# --- what survives the settings page re-importing this module -----------------------
# main.py only drops this module from sys.modules when its settings are saved, so the
# decoded art and the CheerLights feed are kept on an object under a key of their own.
# The key reads as this plugin's, so main.py lets it go when the plugin is switched off.
class Keep:
    pass


KEY = "plugins." + NAME + ".keep"
K = sys.modules.get(KEY)
if K is None:
    K = Keep()
    K.art = None
    K.feed = None
    sys.modules[KEY] = K


def rnd():
    return random.getrandbits(16) / 65536


# --- art --------------------------------------------------------------------------------
def plain_bead(art):
    # a bead of icing drawn here, for when art.bin can't be read: a disc lit from the top
    # left, with a soft shadow down and to the right (premultiplied RGBA)
    buf = bytearray(7 * 7 * 4)
    for y in range(7):
        for x in range(7):
            dx, dy = x - 3, y - 3
            d2 = dx * dx + dy * dy
            i = (y * 7 + x) * 4
            if d2 <= 5:
                v = 255 if (dx + 1) ** 2 + (dy + 1) ** 2 <= 1 else (228 if d2 <= 2 else 190)
                buf[i] = buf[i + 1] = buf[i + 2] = v
                buf[i + 3] = 255
            elif (dx - 1) ** 2 + (dy - 1) ** 2 <= 6:
                buf[i + 3] = 80
    art.bead_buf = buf
    return image(7, 7, buf)


def plain_biscuit(b):
    b.pen = color.rgb(110, 70, 40)
    b.clear()
    for inset, rgb in ((1, (120, 62, 28)), (3, (168, 98, 48)), (9, (182, 110, 56))):
        b.pen = color.rgb(*rgb)
        b.rectangle(inset + 4, inset, 120 - inset * 2, 128 - inset * 2)
        b.rectangle(inset, inset + 4, 128 - inset * 2, 120 - inset * 2)


def load_art():
    art = Keep()
    art.bg = image(128, 128)
    art.face = image(128, 128)
    art.face_view = memoryview(art.face)
    art.sprites = {}
    try:
        with open(HERE + "/art.bin", "rb") as f:
            data = f.read()
        if data[:4] != b"GBC1":
            raise ValueError("not art.bin")
        o = struct.unpack("<6I", data[4:28])
        art.bg.load_into(memoryview(data)[o[0]:o[0] + o[1]])
        sheet = image.load(data[o[2]:o[2] + o[3]])
        for name, (x, y, w, h, ax, ay) in json.loads(data[o[4]:o[4] + o[5]]).items():
            pic = image(w, h)
            pic.blit(sheet, rect(x, y, w, h), rect(0, 0, w, h))
            art.sprites[name] = (pic, ax, ay)
        sheet = data = None
    except Exception as e:  # noqa: BLE001  a clock still runs without its pictures
        print(NAME + ": no art, plain biscuit:", repr(e))
        art.sprites = {}
        plain_biscuit(art.bg)
    if "bead" not in art.sprites:
        art.sprites["bead"] = (plain_bead(art), 3, 3)
    gc.collect()
    return art


def tinted(colour):
    # the white bead in a colour: its shading becomes the colour, its highlight stays white
    pic = SPR["bead"][0]
    if colour is None:
        return pic
    tr, tg, tb = colour
    out = image(pic.width, pic.height)
    src = memoryview(pic)
    dst = memoryview(out)
    for i in range(0, len(src), 4):
        a = src[i + 3]
        v = src[i + 1]
        hi = 0
        if a:
            hi = min(255, max(0, (v * 255 // a - 214) * 6))
        r, g, b = tr * v // 255, tg * v // 255, tb * v // 255
        dst[i] = r + (v - r) * hi // 255
        dst[i + 1] = g + (v - g) * hi // 255
        dst[i + 2] = b + (v - b) * hi // 255
        dst[i + 3] = a
    return out


@micropython.native
def stamp(dst, ox, oy, s, a, b, bead):
    # beads a to b of stroke s, onto dst with the cell's corner at ox, oy
    blit = dst.blit
    for i in range(a * 2, b * 2, 2):
        blit(bead, ox + s[i], oy + s[i + 1])


def glyph_pic(ch):
    # a digit in the current colour, piped once into a picture of its own, for redrawing
    # the whole face in one go
    pic = cache.get(ch)
    if pic is None:
        pic = image(25, CELL_H)
        for s in GLYPHS[ch]:
            stamp(pic, 0, 0, s, 0, len(s) // 2, bead)
        cache[ch] = pic
    return pic


def warm():
    # one more digit into the cache, in a quiet frame
    for ch in "0123456789:-":
        if ch not in cache:
            glyph_pic(ch)
            return


# --- the face -------------------------------------------------------------------------
shift = 0


def shift_for(text):
    # a 12-hour time with one hour digit sits in the middle
    return -12 if text[0] == " " else 0


def cx0(cell):
    return BOX_X[cell] - 4 + shift


def rebuild(text):
    # the face with text settled on it, at once
    global shift, face_text
    memoryview(face)[:] = memoryview(bg)
    shift = shift_for(text)
    for i in range(5):
        if text[i] != " ":
            face.blit(glyph_pic(text[i]), cx0(i), CELL_Y)
    face_text = text


def put(name, x, y):
    s = SPR.get(name)
    if s is not None:
        screen.blit(s[0], int(x) - s[1], int(y) - s[2])


def ease(p):
    return p * p * (3 - 2 * p)


# --- the moments: generators, run a step a frame ------------------------------------------
T = 0  # this frame's ticks_ms


def tween(ms):
    t0 = T
    while True:
        p = time.ticks_diff(T, t0) / ms
        if p >= 1.0:
            return
        yield p


JIT = (0, 1, 0, 2, 1, 0, 1, 2, 0, 1, 2, 0, 1, 0, 2, 1)


def ridge(x, y, size, bd):
    # the icing pushed along in front of the knife's blade, which ends at x, y
    if size < 0.06:
        return
    cols = 1 if size < 0.5 else (2 if size < 1.2 else 3)
    blit = screen.blit
    x = int(x) + 1
    y = int(y)
    for k in range(13):
        yy = y - 6 - k * 3
        for c in range(cols):
            blit(bd, x + c * 2 + JIT[k + c], yy)


def scrape(cells, bd):
    # the knife comes down at the left of the cells, sweeps right taking the icing off
    # (the biscuit is copied back behind it) and lifts away with the icing on it
    x0 = cx0(cells[0])
    x1 = cx0(cells[-1]) + CELL_W[cells[-1]]
    ky = CELL_Y + CELL_H + 1
    for p in tween(380):
        put("knife", x0 - 1, -6 + (ky + 6) * ease(p))
        yield
    done = x0
    span = x1 - x0
    amount = 0.0
    for p in tween(span / KNIFE_SPEED):
        kx = x0 + int(span * p)
        clear(cells, done, kx)
        done = kx
        amount = p * len(cells) * 1.3
        ridge(kx, ky, amount, bd)
        put("knife", kx, ky)
        yield
    clear(cells, done, x1)
    for p in tween(380):
        e = p * p
        x = x1 + 16 * e
        y = ky - (ky + 8) * e
        ridge(x, y, amount, bd)
        put("knife", x, y)
        yield


def clear(cells, a, b):
    for c in cells:
        l = cx0(c)
        r = l + CELL_W[c]
        lo = max(a, l)
        hi = min(b, r)
        if hi > lo:
            area = rect(lo, CELL_Y, hi - lo, CELL_H)
            face.blit(bg, area, area)


def pipe(jobs, bd):
    # the bag glides to each stroke's start and pipes it, bead by bead, into face
    bx, by = 150, 20
    for cell, ch in jobs:
        ox = cx0(cell)
        for s in GLYPHS[ch]:
            n = len(s) // 2
            tx, ty = ox + s[0] + 3, CELL_Y + s[1] + 3
            sx, sy = bx, by
            for p in tween(110 + (abs(tx - sx) + abs(ty - sy)) * 3):
                e = ease(p)
                put("bag", sx + (tx - sx) * e, sy + (ty - sy) * e - 10 * p * (1 - p))
                yield
            laid = 0
            t0 = T
            while laid < n:
                want = min(n, 1 + int(time.ticks_diff(T, t0) * PIPE_SPEED))
                stamp(face, ox, CELL_Y, s, laid, want, bd)
                laid = want
                bx, by = ox + s[laid * 2 - 2] + 3, CELL_Y + s[laid * 2 - 1] + 3
                put("bag", bx, by)
                if laid < n:
                    yield
    sx, sy = bx, by
    for p in tween(450):
        e = ease(p)
        put("bag", sx + (150 - sx) * e, sy - 24 * e)
        yield


def minute(text):
    # the digits that change are scraped off and piped again
    global face_text
    old = face_text
    changed = [i for i in range(5) if old[i] != text[i]]
    cells = list(range(changed[0], changed[-1] + 1))
    yield from scrape(cells, bead)
    face_text = text  # from here the face is on its way to text
    yield from pipe([(i, text[i]) for i in cells if text[i] != " "], bead)


def recolour(text, old_bead):
    # a new colour: all of the icing scraped off and piped again in it
    global face_text
    cells = [i for i in range(5) if face_text[i] != " "]
    yield from scrape(list(range(cells[0], cells[-1] + 1)), old_bead)
    face_text = text
    yield from pipe([(i, text[i]) for i in range(5) if text[i] != " "], bead)


def hour(text):
    # a fresh biscuit slides in, the whole time is piped on it, and the gingerbread man
    # celebrates with sprinkles
    global face_text, shift
    for p in tween(1100):
        off = int(128 * ease(p))
        screen.blit(face, -off, 0)
        screen.blit(bg, 128 - off, 0)
        yield
    memoryview(face)[:] = memoryview(bg)
    shift = shift_for(text)
    face_text = text
    yield from pipe([(i, text[i]) for i in range(5) if text[i] != " "], bead)
    yield from celebrate()


def celebrate():
    if SPR.get("man0") is None:
        return
    for p in tween(1500):
        k = (T // 85) % 4
        put("man%d" % RUN[k], -16 + 80 * p, FEET - (k & 1))
        yield
    flakes = []
    for p in tween(650):
        if 0.4 < p < 0.8:
            throw(flakes, 64, FEET - 26, 10)  # a handful a frame, not all at once
        put("man3", 64, FEET - 40 * p * (1 - p))
        fall(flakes)
        yield
    t0 = T
    x = 64
    while flakes or x < 150:
        x = 64 + time.ticks_diff(T, t0) * 0.07
        if x < 150:
            k = (T // 85) % 4
            put("man%d" % RUN[k], x, FEET - (k & 1))
        fall(flakes)
        yield


G = 0.0004  # sprinkles' gravity, px per ms per ms


def throw(flakes, x, y, n):
    if len(flakes) > 70:
        return
    for _ in range(n):
        vy = -0.17 - rnd() * 0.13
        top = y - vy * vy / (2 * G)
        land = max(10, top) + rnd() * (118 - max(10, top))
        name = "s%d%d" % (random.getrandbits(8) % 6, random.getrandbits(2))
        flakes.append([x - 3 + rnd() * 6, y, (rnd() - 0.5) * 0.15, vy, land, SPR[name][0], T])


def fall(flakes):
    blit = screen.blit
    for f in flakes[:]:
        t = time.ticks_diff(T, f[6])
        x = f[0] + f[2] * t
        y = f[1] + (f[3] + G * t / 2) * t
        if x < -2 or x > 130:
            flakes.remove(f)
        elif f[3] + G * t > 0 and y >= f[4]:
            # landed: it stays on the biscuit
            face.blit(f[5], int(x) - 1, int(y) - 1)
            flakes.remove(f)
        else:
            blit(f[5], int(x) - 1, int(y) - 1)


# --- the CheerLights colour -------------------------------------------------------------
VIVID = {
    "red": (255, 0, 0), "green": (0, 255, 0), "blue": (0, 48, 255), "cyan": (0, 255, 230),
    "white": None, "warmwhite": (255, 190, 110), "oldlace": (255, 190, 110), "purple": (150, 0, 255),
    "magenta": (255, 0, 200), "yellow": (255, 220, 0), "orange": (255, 100, 0), "pink": (255, 80, 150),
}
POLL_MS = 30000
RETRY_MS = 60000


class Feed:
    # the latest colour from ThingSpeak channel 1417 over plain HTTP (no TLS handshake to
    # stall a frame); copied in small from the CheerLights Scenes plugin
    def __init__(self):
        from fetch import AsyncFetch

        self.AsyncFetch = AsyncFetch
        self.api = AsyncFetch("api.thingspeak.com", use_tls=False, timeout=10)
        self.api.on_complete(self._done)
        self.api.on_error(self._failed)
        self.busy = False
        self.next_at = None
        self.colour = None
        self.known = False  # a colour has been read
        self.serial = 0

    def due(self):
        return self.next_at is None or time.ticks_diff(time.ticks_ms(), self.next_at) >= 0

    def update(self):
        t = time.ticks_ms()
        if not self.busy:
            if not self.due():
                return
            try:
                self.api.fetch("/channels/1417/feeds.json?results=1", interval=0)
            except Exception:  # noqa: BLE001
                self.api.reset()
                self.next_at = time.ticks_add(t, RETRY_MS)
                return
            self.busy = True
        try:
            status = self.api.update()
        except Exception as e:  # noqa: BLE001
            print(NAME + ": cheerlights poll failed:", repr(e))
            self.busy = False
            self.next_at = time.ticks_add(t, RETRY_MS)
            return
        if status == self.AsyncFetch.DONE or status == self.AsyncFetch.ERROR:
            self.busy = False

    def _failed(self, fetch):
        self.next_at = time.ticks_add(time.ticks_ms(), RETRY_MS)
        return True

    def _done(self, fetch):
        self.next_at = time.ticks_add(time.ticks_ms(), POLL_MS)
        try:
            feeds = fetch.to_json()["feeds"]
            name = (feeds[-1].get("field1") or "").strip().lower()
        except Exception:  # noqa: BLE001
            return
        if name not in VIVID:
            return
        rgb = VIVID[name]
        if not self.known or rgb != self.colour:
            self.colour = rgb
            self.known = True
            self.serial += 1


def wanted_colour():
    if cheer and K.feed is not None and K.feed.known:
        return K.feed.colour
    return TINTS[icing]


# --- time -------------------------------------------------------------------------------
# Worked out once a second, not every frame: a frame that makes nothing new leaves the
# garbage collector alone (a collection of the 8 MB heap can take tens of milliseconds).
tick = None
tick_at = 0
offset_for = None
offset = 0
LOCAL = 0  # local time in whole seconds: ints, the board's floats are single precision
FRAC = 0  # ms into this second


def clock():
    global tick, tick_at, offset_for, offset, LOCAL, FRAC
    now = time.time()
    if now != offset_for:
        offset_for = now
        offset = timezones.utc_offset(now) * 60
    LOCAL = now + offset
    ms = time.ticks_ms()
    if LOCAL != tick or time.ticks_diff(ms, tick_at) >= 1000:
        tick, tick_at = LOCAL, ms
    FRAC = min(999, time.ticks_diff(ms, tick_at))


def text_at(local):
    tm = time.gmtime(local)
    if tm[0] < 2025:
        return "--:--"
    h, m = tm[3], tm[4]
    if twelve:
        return "%2d:%02d" % (h % 12 or 12, m)
    return "%02d:%02d" % (h, m)


def is_hour(old, new):
    return "-" in old or "-" in new or old[:2] != new[:2] or shift_for(old) != shift_for(new)


def lead(old, new):
    # ms before the minute to start the knife, so the new icing starts on the minute
    if is_hour(old, new) or old == new:
        return 0
    changed = [i for i in range(5) if old[i] != new[i]]
    span = cx0(changed[-1]) + CELL_W[changed[-1]] - cx0(changed[0])
    return 910 + int(span / KNIFE_SPEED)


# demo: time runs a minute at a go whenever the clock is idle, round each hour
demo_base = None
demo_m = 0
demo_text = ""


def demo_clock(real):
    global demo_base, demo_m, demo_text
    if demo_base is None:
        demo_base = real - real % 3600 + 57 * 60
        demo_m = 0
        demo_text = text_at(demo_base)
    if event is None and face_text == demo_text and time.ticks_diff(T, idle_at) > 2500:
        demo_m += 56 if demo_m % 60 == 4 else 1
        demo_text = text_at(demo_base + demo_m * 60)
    return demo_base + demo_m * 60


# --- running ----------------------------------------------------------------------------
if K.art is None:
    K.art = load_art()
art = K.art
bg = art.bg
face = art.face
SPR = art.sprites
colour = wanted_colour()
bead = tinted(colour)
cache = {}
for _ch in "0123456789:-":
    glyph_pic(_ch)
face_text = "-----"
clock()
rebuild(text_at(LOCAL))
event = None
last = None
idle_at = 0
crashes = []
on_at = 0
sec = None  # the second the next few were worked out for
text = nxt = ""
lead_for = lead_to = None
lead_ms = 0


def error_log():
    import os

    try:
        os.stat("/sd")
        try:
            os.mkdir("/sd/" + NAME)
        except OSError:
            pass
        return "/sd/" + NAME + "/errors.txt"
    except OSError:
        return HERE + "/errors.txt"


def update():
    # a crash is written to a log and the clock starts again, unless it keeps happening
    global event, sec
    try:
        run()
    except Exception as e:  # noqa: BLE001
        now = time.ticks_ms()
        crashes[:] = [t for t in crashes if time.ticks_diff(now, t) < 120000] + [now]
        try:
            with open(error_log(), "a") as f:
                f.write("--- crash %d\n" % len(crashes))
                sys.print_exception(e, f)
        except Exception:  # noqa: BLE001
            pass
        if len(crashes) > 3:
            raise
        event = None
        sec = None
        clock()
        rebuild(text_at(LOCAL))


def set_colour(new):
    global colour, bead, cache
    colour = new
    bead = tinted(colour)
    cache = {}  # refilled a digit a frame while nothing else is going on


def run():
    global T, last, event, idle_at, on_at, sec, text, nxt, lead_for, lead_to, lead_ms
    T = time.ticks_ms()
    gap = 99999 if last is None else time.ticks_diff(T, last)
    last = T
    clock()
    local, frac = LOCAL, FRAC
    if demo:
        local, frac = demo_clock(local), 0
    if local != sec:
        sec = local
        text = text_at(local)
        nxt = text if demo else text_at(local - local % 60 + 60)
    left = (60 - local % 60) * 1000 - frac  # ms to the next minute
    if gap > 1500:
        # on screen again (or for the first time): whatever was being piped is dropped and
        # the face is redrawn
        event = None
        rebuild(text)
        idle_at = on_at = T
    if event is None:
        want = text
        if nxt is not text:
            if lead_for is not face_text or lead_to is not nxt:
                lead_for, lead_to, lead_ms = face_text, nxt, lead(face_text, nxt)
            if left <= lead_ms:
                want = nxt
        new = wanted_colour()
        if want != face_text:
            if is_hour(face_text, want):
                if new != colour:
                    set_colour(new)  # the fresh biscuit is iced in it straight away
                event = hour(want)
            else:
                event = minute(want)
        elif new != colour and "-" not in face_text and (demo or left > 12000):
            # a new colour, if there's time to pipe it all before the minute
            old_bead = bead
            set_colour(new)
            event = recolour(want, old_bead)
    memoryview(screen)[:] = art.face_view
    if event is not None:
        try:
            next(event)
        except StopIteration:
            event = None
            idle_at = T
    if event is None and len(cache) < 12:
        warm()
    if cheer:
        poll(left)


def poll(left):
    # the feed is read only while the clock is on screen, never while icing is going on,
    # not in the seconds before a minute (the first read can stall for DNS), and not while
    # the clock fades in (main.py's fades want frames under 25 ms)
    f = K.feed
    quiet = event is None and (demo or left > 4000) and time.ticks_diff(T, on_at) > 2500
    if f is None:
        if not quiet:
            return
        try:
            f = K.feed = Feed()
        except Exception as e:  # noqa: BLE001
            print(NAME + ": no cheerlights:", repr(e))
            return
    if f.busy or (quiet and f.due()):
        f.update()


# --- the settings page --------------------------------------------------------------------
def process_config(form):
    out = {
        "hours": "12" if form.get("hours") == "12" else "24",
        "icing": form.get("icing") if form.get("icing") in TINTS else "white",
        # a switch that's off isn't posted at all
        "cheer": "on" if form.get("cheer") == "on" else "off",
        "demo": "on" if form.get("demo") == "on" else "off",
    }
    with open(HERE + "/config.json", "w") as f:
        json.dump(out, f)
