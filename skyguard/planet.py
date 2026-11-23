# the shapes of a planet: sums of waves round its whole width, so they join up where it
# wraps. carve() is viper (it fills a thousand heights in a blink on the board); the game
# uses it for the ground under the pods, the drawing for the far range, the rocks in front
# and the waves in the ground's layers
import math
import random
from array import array

SIN = array("i", [int(math.sin(i * 2 * math.pi / 256) * 1024) for i in range(256)])
MAX_WAVES = 8


@micropython.viper
def carve(h: ptr8, n: int, sin: ptr32, spec: ptr32):
    # h[0..n) = base minus each wave, clamped. spec: base, lowest, highest, wave count,
    # then for each wave: cycles round the planet, phase (0..255), height (px, signed), and
    # its shape (0: smooth, 1: sharp peaks and round valleys)
    base = spec[0]
    lo = spec[1]
    hi = spec[2]
    k = spec[3]
    i = 0
    while i < n:
        v = base << 10
        j = 0
        while j < k:
            b = 4 + j * 4
            a = (spec[b] * i * 256 // n + spec[b + 1]) & 255
            s = sin[a]
            if spec[b + 3] != 0:
                if s < 0:
                    s = 0 - s
                s = 1024 - s
            v -= spec[b + 2] * s
            j += 1
        v = v >> 10
        if v < lo:
            v = lo
        if v > hi:
            v = hi
        h[i] = v
        i += 1


@micropython.viper
def squeeze(h: ptr8, n: int, prof: ptr8, lo: int, span: int):
    # the ground for the minimap: for each of its 128 columns the highest point of the
    # n / 128 world columns under it, as a row from 0 (lo) to 9 (lo + span)
    per = n >> 7
    c = 0
    while c < 128:
        top = 255
        i = 0
        while i < per:
            v = int(h[c * per + i])
            if v < top:
                top = v
            i += 1
        r = (top - lo) * 9 // span
        if r < 0:
            r = 0
        if r > 9:
            r = 9
        prof[c] = r
        c += 1


def make(h, spec, n, base, lo, hi, waves):
    # a new shape into h. waves: (lowest, highest cycles round the planet), (lowest,
    # highest height) and the shape (0 or 1) of each
    spec[0] = base
    spec[1] = lo
    spec[2] = hi
    spec[3] = len(waves)
    for j, (cyc, amp, kind) in enumerate(waves):
        b = 4 + j * 4
        spec[b] = random.randint(cyc[0], cyc[1])
        spec[b + 1] = random.randrange(256)
        spec[b + 2] = random.randint(amp[0], amp[1])
        spec[b + 3] = kind
    carve(h, n, SIN, spec)


def new_spec():
    return array("i", [0] * (4 + 4 * MAX_WAVES))
