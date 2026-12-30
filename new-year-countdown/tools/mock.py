"""Just enough of the Art Matrix for New Year Countdown to run on this computer: the
screen (an RGBA8888 128x128 picture), the ticks clock, plugin_config, importing by path,
micropython.viper run as plain Python, and a pretend CheerLights feed (fetch.AsyncFetch)
that plays SCRIPT, a list of (ms, name, hex) entries; those before 0 are the history.

Copied from Seaside's mock. It follows the board where it matters for viper code: ptr32
reads give signed 32-bit numbers and writes keep the low 32 bits. Unlike the board it
raises on a negative index or a byte out of range, to catch mistakes that would silently
scribble there. No numpy, so it also runs under PyPy, which runs viper far faster.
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


# the board's real-time clock (UTC), from a fixed start if set_clock() is called, and the
# firmware's time zones (UTC here)
_wall = _time.time
_time.mktime = lambda t: __import__('calendar').timegm(tuple(t[:6]) + (0, 0, 0))


def set_clock(epoch):
    _time.time = lambda: epoch + clock["ms"] // 1000


tz = types.ModuleType("timezones")
tz.utc_offset = lambda now: 0
sys.modules["timezones"] = tz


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


# the CheerLights feed -----------------------------------------------------------------
SCRIPT = []
FETCH_LOG = []


class HTTPException(Exception):
    pass


class AsyncFetch:
    IDLE, FETCHING, DONE, ERROR = 0, 1, 2, 3

    def __init__(self, host, port=None, use_tls=True, **kw):
        self.host = host
        self.path = None
        self.left = 0
        self._c = self._e = None
        self.http_status = None

    def on_complete(self, h):
        self._c = h

    def on_error(self, h):
        self._e = h

    def fetch(self, path, interval=None, **kw):
        if self.left:
            raise RuntimeError("Cannot interrupt a running fetch...")
        self.path = path
        self.left = 3  # frames until the reply

    def reset(self):
        self.left = 0

    def update(self):
        if not self.left:
            return self.IDLE
        self.left -= 1
        if self.left:
            return self.FETCHING
        n = int(self.path.rsplit("=", 1)[1])
        now = clock["ms"]
        rows = [(i + 1, name, hexrgb) for i, (at, name, hexrgb) in enumerate(SCRIPT) if at <= now]
        rows = rows[-n:]
        FETCH_LOG.append((now, self.path, len(rows)))
        self.json = {"channel": {"id": 1417}, "feeds": [
            {"created_at": "", "entry_id": i, "field1": name, "field2": hexrgb} for i, name, hexrgb in rows]}
        self.http_status = 200
        self._c(self)
        return self.DONE

    def to_json(self):
        return self.json


fetch_mod = types.ModuleType("fetch")
fetch_mod.AsyncFetch = AsyncFetch
fetch_mod.HTTPException = HTTPException
sys.modules["fetch"] = fetch_mod


def frame_bytes(picture=None):
    # the screen as RGB bytes, for Pillow
    p = picture or builtins.screen
    b = bytes(p)
    out = bytearray(len(b) // 4 * 3)
    out[0::3] = b[0::4]
    out[1::3] = b[1::4]
    out[2::3] = b[2::4]
    return bytes(out)
