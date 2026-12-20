"""Just enough of the Art Matrix for the Advent Calendar to run on this computer: pictures
(RGBA8888, with pen, rectangle, polygon shapes, blit with scaling and JPEG load_into), the
ticks clock and the board's clock, timezones, plugin_config, config.delay, machine, importing
by path, micropython.viper run as plain Python, a pretend CheerLights feed, and the SD card:
/sd/... is read from SD_ROOT on this computer (set it to a folder, or None for no card).

From CheerLights Scenes' mock: ptr32 reads give signed 32-bit numbers and writes keep the low
32 bits; unlike the board a negative index raises, to catch scribbling.
"""

import builtins
import calendar
import importlib.abc
import importlib.util
import io
import os
import sys
import time as _time
import types

from PIL import Image, ImageDraw

# the clocks ------------------------------------------------------------------------------
clock = {"ms": 0}
_time.ticks_ms = lambda: clock["ms"]
_time.ticks_us = lambda: clock["ms"] * 1000
_time.ticks_diff = lambda a, b: a - b
_time.ticks_add = lambda a, b: a + b
_time.mktime = lambda t: calendar.timegm(tuple(t[:6]) + (0, 0, 0))
_wall = {"epoch": int(_time.time())}
_time.time = lambda: _wall["epoch"] + clock["ms"] // 1000


def set_clock(epoch):
    _wall["epoch"] = epoch


tz = types.ModuleType("timezones")
tz.utc_offset = lambda now: 0
sys.modules["timezones"] = tz

cfgmod = types.ModuleType("config")
cfgmod.delay = 10
sys.modules["config"] = cfgmod

machine = types.ModuleType("machine")


class _Pin:
    class board:
        SD_SCLK = SD_CMD = SD_SD0 = SD_CS = 0

    OUT = 1

    def __init__(self, *a, **k):
        pass


machine.Pin = _Pin
machine.SPI = lambda *a, **k: None
sys.modules["machine"] = machine

# the SD card ----------------------------------------------------------------------------
SD_ROOT = None
_open = builtins.open
_listdir = os.listdir


def _host(path):
    if isinstance(path, str) and (path == "/sd" or path.startswith("/sd/")):
        if SD_ROOT is None:
            raise OSError(2, "no card")
        return SD_ROOT + path[3:]
    return path


def _mock_open(path, *a, **k):
    return _open(_host(path), *a, **k)


def _mock_listdir(path="."):
    if path == "/":
        return ["sd", "lib"] if SD_ROOT else ["lib"]
    return _listdir(_host(path))


builtins.open = _mock_open
os.listdir = _mock_listdir
_statvfs = os.statvfs
os.statvfs = lambda p: _statvfs(_host(p))


# pictures ------------------------------------------------------------------------------
class Colour:
    def __init__(self, r, g, b, a=255):
        self.rgba = (int(r), int(g), int(b), int(a))


class _color:
    @staticmethod
    def rgb(r, g, b, a=255):
        return Colour(r, g, b, a)


_color.black = Colour(0, 0, 0)
_color.white = Colour(255, 255, 255)


class vec2:
    def __init__(self, x, y):
        self.x, self.y = x, y


class Shape:
    def __init__(self, points):
        self.points = points


class _shape:
    @staticmethod
    def custom(points):
        return Shape([(p.x, p.y) for p in points])

    @staticmethod
    def rectangle(x, y, w, h):
        return Shape([(x, y), (x + w, y), (x + w, y + h), (x, y + h)])


class rect:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h


class Picture(bytearray):
    X4 = 4
    OFF = 0

    def __init__(self, w, h):
        super().__init__(w * h * 4)
        self.width, self.height = w, h
        self.pen = _color.black
        self.alpha = 255
        self.antialias = 0
        self.clip = rect(0, 0, w, h)

    def _pil(self):
        return Image.frombytes("RGBA", (self.width, self.height), bytes(self))

    def _put(self, im):
        self[:] = im.tobytes()

    def _paint(self, mask):
        # the pen through an L mask, blended over
        r, g, b, a = self.pen.rgba
        a = a * self.alpha // 255
        base = self._pil()
        layer = Image.new("RGBA", base.size, (r, g, b, 255))
        m = mask.point(lambda v: v * a // 255)
        base.paste(layer, (0, 0), m)
        base.putalpha(255)
        self._put(base)

    def clear(self):
        self.rectangle(0, 0, self.width, self.height)

    def rectangle(self, x, y, w, h):
        x, y, w, h = int(x), int(y), int(w), int(h)
        if w <= 0 or h <= 0:
            return
        mask = Image.new("L", (self.width, self.height), 0)
        ImageDraw.Draw(mask).rectangle((x, y, x + w - 1, y + h - 1), fill=255)
        self._paint(mask)

    def shape(self, s):
        mask = Image.new("L", (self.width, self.height), 0)
        ImageDraw.Draw(mask).polygon(s.points, fill=255)
        self._paint(mask)

    def blit(self, src, a, b=None):
        if b is None and isinstance(a, rect):
            sr, dr = rect(0, 0, src.width, src.height), a
        elif b is None or not isinstance(a, rect):
            x, y = (a.x, a.y) if isinstance(a, vec2) else (a, b)
            sr, dr = rect(0, 0, src.width, src.height), rect(x, y, src.width, src.height)
        else:
            sr, dr = a, b
        if dr.w <= 0 or dr.h <= 0 or sr.w <= 0 or sr.h <= 0:
            return
        part = src._pil().crop((int(sr.x), int(sr.y), int(sr.x + sr.w), int(sr.y + sr.h)))
        part = part.resize((int(dr.w), int(dr.h)), Image.NEAREST)
        if self.alpha < 255:
            part.putalpha(part.getchannel("A").point(lambda v: v * self.alpha // 255))
        base = self._pil()
        base.alpha_composite(part, (int(dr.x), int(dr.y))) if dr.x >= 0 and dr.y >= 0 else base.paste(part, (int(dr.x), int(dr.y)), part)
        base.putalpha(255)
        self._put(base)

    def load_into(self, data):
        im = Image.open(io.BytesIO(bytes(data))).convert("RGBA")
        if im.size != (self.width, self.height):
            raise ValueError("size")
        self._put(im)


# micropython.viper, with the board's pointer behaviour --------------------------------------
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


PTRS = {"ptr8": P8, "ptr32": P32}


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

# settings --------------------------------------------------------------------------------
SETTINGS = {}
pc = types.ModuleType("plugin_config")


def plugin_config(name, defaults):
    out = dict(defaults)
    out.update(SETTINGS)
    return out


pc.plugin_config = plugin_config
sys.modules["plugin_config"] = pc

# the firmware's builtins ---------------------------------------------------------------------
builtins.const = lambda v: v
builtins.color = _color
builtins.shape = _shape
builtins.rect = rect
builtins.vec2 = vec2
builtins.image = Picture
builtins.ptr8 = "ptr8"
builtins.ptr32 = "ptr32"
builtins.screen = Picture(128, 128)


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

# the CheerLights feed: always COLOUR -----------------------------------------------------------
COLOUR = ["red", "#FF0000"]


class AsyncFetch:
    IDLE, FETCHING, DONE, ERROR = 0, 1, 2, 3

    def __init__(self, host, port=None, use_tls=True, **kw):
        self.left = 0
        self._c = self._e = None
        self.http_status = None

    def on_complete(self, h):
        self._c = h

    def on_error(self, h):
        self._e = h

    def fetch(self, path, interval=None, **kw):
        self.left = 3

    def reset(self):
        self.left = 0

    def update(self):
        if not self.left:
            return self.IDLE
        self.left -= 1
        if self.left:
            return self.FETCHING
        self.json = {"feeds": [{"entry_id": 1, "field1": COLOUR[0], "field2": COLOUR[1]}]}
        self.http_status = 200
        self._c(self)
        return self.DONE

    def to_json(self):
        return self.json


fetch_mod = types.ModuleType("fetch")
fetch_mod.AsyncFetch = AsyncFetch
sys.modules["fetch"] = fetch_mod


def frame_rgb(picture=None):
    p = picture or builtins.screen
    return Image.frombytes("RGBA", (128, 128), bytes(p)).convert("RGB")
