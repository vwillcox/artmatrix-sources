"""Just enough of the Art Matrix for Seaside to run on this computer: the screen (an RGBA8888
128x128 picture), color, shape, the ticks clock, plugin_config, importing by path, and
micropython.viper run as plain Python.

It follows the board where it matters for viper code: ptr32 reads give signed 32-bit
numbers and writes keep the low 32 bits, as on the RP2350. Unlike the board it raises on
a negative index or a byte out of range, to catch mistakes that would silently scribble
there. No numpy, so it also runs under PyPy, which runs the viper kernels far faster.
Only calls that exist on the board are here (see the Coral Reefs mock, board.py).
"""

import builtins
import importlib.abc
import importlib.util
import os
import sys
import time as _time
import types

# the clock ---------------------------------------------------------------------------
clock = {"ms": 0}
_time.ticks_ms = lambda: clock["ms"]
_time.ticks_us = lambda: clock["ms"] * 1000
_time.ticks_diff = lambda a, b: a - b
_time.ticks_add = lambda a, b: a + b


# colours and shapes --------------------------------------------------------------------
class Colour:
    def __init__(self, r, g, b, a=255):
        self.rgba = (int(r), int(g), int(b), int(a))


class _color:
    @staticmethod
    def rgb(r, g, b, a=255):
        return Colour(r, g, b, a)


_color.black = Colour(0, 0, 0)
_color.white = Colour(255, 255, 255)


class Shape:
    def __init__(self, x, y, w, h):
        self.box = (int(x), int(y), int(w), int(h))


class _shape:
    @staticmethod
    def rectangle(x, y, w, h):
        return Shape(x, y, w, h)


class rect:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h


class Picture(bytearray):
    # a bytearray, so memoryview() works on it under any Python
    def __init__(self, w, h):
        super().__init__(w * h * 4)
        self.width, self.height = w, h
        self.pen = _color.black
        self.alpha = 255
        self.antialias = 0
        self.clip = rect(0, 0, w, h)

    def _fill(self, x, y, w, h):
        r, g, b, a = self.pen.rgba
        a = a * self.alpha // 255
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.width, x + w), min(self.height, y + h)
        k = 255 - a
        for yy in range(y0, y1):
            for xx in range(x0, x1):
                i = (yy * self.width + xx) * 4
                self[i] = (r * a + self[i] * k) // 255
                self[i + 1] = (g * a + self[i + 1] * k) // 255
                self[i + 2] = (b * a + self[i + 2] * k) // 255
                self[i + 3] = 255

    def clear(self):
        self._fill(0, 0, self.width, self.height)

    def rectangle(self, x, y, w, h):
        self._fill(int(x), int(y), int(w), int(h))

    def shape(self, s):
        self._fill(*s.box)


# micropython.viper, with the board's pointer behaviour ----------------------------------
class P32:
    __slots__ = ("m",)

    def __init__(self, obj):
        m = memoryview(obj)
        self.m = m if m.format == "i" else m.cast("B").cast("i")

    def __getitem__(self, i):
        if i < 0:
            raise IndexError("negative ptr32 index %d" % i)
        return self.m[i]

    def __setitem__(self, i, v):
        if i < 0:
            raise IndexError("negative ptr32 index %d" % i)
        self.m[i] = ((v + 0x80000000) & 0xFFFFFFFF) - 0x80000000


class P16:
    __slots__ = ("m",)

    def __init__(self, obj):
        m = memoryview(obj)
        self.m = m if m.format == "H" else m.cast("B").cast("H")

    def __getitem__(self, i):
        if i < 0:
            raise IndexError("negative ptr16 index %d" % i)
        return self.m[i]

    def __setitem__(self, i, v):
        if i < 0 or v < 0 or v > 65535:
            raise IndexError("ptr16[%d] = %d" % (i, v))
        self.m[i] = v


class P8:
    __slots__ = ("m",)

    def __init__(self, obj):
        m = memoryview(obj)
        self.m = m if m.format == "B" else m.cast("B")

    def __getitem__(self, i):
        if i < 0:
            raise IndexError("negative ptr8 index %d" % i)
        return self.m[i]

    def __setitem__(self, i, v):
        if i < 0 or v < 0 or v > 255:
            raise IndexError("ptr8[%d] = %d" % (i, v))
        self.m[i] = v


PTRS = {"ptr8": P8, "ptr16": P16, "ptr32": P32}


def viper(fn):
    hints = fn.__annotations__
    names = fn.__code__.co_varnames[:fn.__code__.co_argcount]
    kinds = [PTRS.get(hints.get(n)) for n in names]

    def wrapped(*args):
        return fn(*[k(a) if k else a for k, a in zip(kinds, args)])
    wrapped.__name__ = fn.__name__
    return wrapped


micropython = types.ModuleType("micropython")
micropython.viper = viper
micropython.native = lambda f: f
micropython.const = lambda v: v
sys.modules["micropython"] = micropython

# settings ----------------------------------------------------------------------------
SETTINGS = {}
pc = types.ModuleType("plugin_config")


def plugin_config(name, defaults):
    out = dict(defaults)
    out.update(SETTINGS)
    return out


pc.plugin_config = plugin_config
sys.modules["plugin_config"] = pc

# builtins the firmware gives plugins ---------------------------------------------------
builtins.const = lambda v: v
builtins.color = _color
builtins.shape = _shape
builtins.rect = rect
builtins.image = Picture
builtins.ptr8 = "ptr8"
builtins.ptr16 = "ptr16"
builtins.ptr32 = "ptr32"
builtins.screen = Picture(128, 128)


# importing by path, as the board does: __import__("/lib/plugins/seaside/kern") ---------
class PathFinder(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path, target=None):
        if not fullname.startswith("/"):
            return None
        if os.path.isdir(fullname):
            return importlib.util.spec_from_file_location(fullname, os.path.join(fullname, "__init__.py"))
        if os.path.exists(fullname + ".py"):
            return importlib.util.spec_from_file_location(fullname, fullname + ".py")
        return None


sys.meta_path.insert(0, PathFinder())


def frame_bytes(picture=None):
    # the screen as RGB bytes, for Pillow
    p = picture or builtins.screen
    b = bytes(p)
    out = bytearray(len(b) // 4 * 3)
    out[0::3] = b[0::4]
    out[1::3] = b[1::4]
    out[2::3] = b[2::4]
    return bytes(out)
