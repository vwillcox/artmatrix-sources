"""Just enough of the Art Matrix's drawing calls to run Stack Clock's drawing code on this
computer: screen, color, and micropython.viper (run as plain Python). Frames come out as
PNGs. Colours are RGBA bytes, as in the board's framebuffer."""

import builtins
import importlib.abc
import importlib.util
import os
import sys
import time as _time
import types

import numpy as np
from PIL import Image, ImageDraw


class Colour:
    def __init__(self, r, g, b, a=255):
        self.rgba = (int(r), int(g), int(b), int(a))


class _color:
    black = Colour(0, 0, 0)

    @staticmethod
    def rgb(r, g, b, a=255):
        return Colour(max(0, min(255, r)), max(0, min(255, g)), max(0, min(255, b)), max(0, min(255, a)))


class Picture:
    def __init__(self, w, h):
        self.width, self.height = w, h
        self.buf = bytearray(w * h * 4)
        self.pen = Colour(0, 0, 0)

    @property
    def arr(self):
        return np.frombuffer(self.buf, np.uint8).reshape(self.height, self.width, 4)

    def __buffer__(self, flags):
        return memoryview(self.buf)

    def _fill(self, mask_slice_y, mask_slice_x, mask=None):
        r, g, b, a = self.pen.rgba
        area = self.arr[mask_slice_y, mask_slice_x].astype(np.float64)
        src = np.array([r, g, b, 255], np.float64)
        k = a / 255.0
        if mask is not None:
            k = k * mask[..., None]
        out = area * (1 - k) + src * k
        self.arr[mask_slice_y, mask_slice_x] = np.clip(np.round(out), 0, 255).astype(np.uint8)

    def clear(self):
        self._fill(slice(0, self.height), slice(0, self.width))

    def rectangle(self, x, y, w, h):
        x0, y0 = max(0, int(x)), max(0, int(y))
        x1, y1 = min(self.width, int(x) + int(w)), min(self.height, int(y) + int(h))
        if x0 < x1 and y0 < y1:
            self._fill(slice(y0, y1), slice(x0, x1))

    def put(self, x, y):
        self.rectangle(x, y, 1, 1)

    def line(self, x0, y0, x1, y1):
        im = Image.new("L", (self.width, self.height), 0)
        ImageDraw.Draw(im).line([(x0, y0), (x1, y1)], fill=255)
        m = np.asarray(im, np.float64) / 255
        self._fill(slice(0, self.height), slice(0, self.width), m)

    def circle(self, x, y, r):
        ys, xs = np.mgrid[0:self.height, 0:self.width]
        m = ((xs - x) ** 2 + (ys - y) ** 2 <= r * r).astype(np.float64)
        self._fill(slice(0, self.height), slice(0, self.width), m)

    def bloom(self, *a):
        pass

    def blit(self, src, x, y):
        x, y = int(x), int(y)
        h, w = src.height, src.width
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.width, x + w), min(self.height, y + h)
        if x0 < x1 and y0 < y1:
            self.arr[y0:y1, x0:x1] = src.arr[y0 - y:y1 - y, x0 - x:x1 - x]


def viper(fn):
    hints = fn.__annotations__

    def wrapped(*args):
        out = []
        for name, value in zip(fn.__code__.co_varnames, args):
            if hints.get(name) == "ptr32":
                if isinstance(value, Picture):
                    value = memoryview(value.buf).cast("i")
                elif not (isinstance(value, memoryview) and value.format == "i"):
                    value = memoryview(value).cast("B").cast("i")
            out.append(value)
        return fn(*out)
    return wrapped


micropython = types.ModuleType("micropython")
micropython.viper = viper
micropython.native = lambda f: f
micropython.const = lambda v: v
sys.modules["micropython"] = micropython
builtins.micropython = micropython  # the board's compiler knows the name without an import
builtins.color = _color
builtins.ptr32 = "ptr32"
builtins.ptr8 = "ptr8"
builtins.screen = Picture(128, 128)
builtins.image = Picture


# a clock that moves only when told
clock = {"ms": 0}
_time.ticks_ms = lambda: clock["ms"]
_time.ticks_us = lambda: clock["ms"] * 1000
_time.ticks_diff = lambda a, b: a - b
_time.ticks_add = lambda a, b: a + b

SETTINGS = {}
pc = types.ModuleType("plugin_config")


def plugin_config(name, defaults):
    out = dict(defaults)
    out.update(SETTINGS)
    return out


pc.plugin_config = plugin_config
sys.modules["plugin_config"] = pc


class PathFinder(importlib.abc.MetaPathFinder):
    # the board imports plugins by path: __import__("/lib/plugins/starlane/view")
    def find_spec(self, fullname, path, target=None):
        if not fullname.startswith("/"):
            return None
        if os.path.isdir(fullname):
            return importlib.util.spec_from_file_location(fullname, os.path.join(fullname, "__init__.py"),
                                                          submodule_search_locations=[])
        if os.path.exists(fullname + ".py"):
            return importlib.util.spec_from_file_location(fullname, fullname + ".py")
        return None


sys.meta_path.insert(0, PathFinder())


def save(path, picture=None, scale=3):
    picture = picture or builtins.screen
    a = picture.arr[..., :3]
    Image.fromarray(a.copy(), "RGB").resize((picture.width * scale, picture.height * scale), Image.NEAREST).save(path)


# the board's wall clock: whole seconds since 1970 (UTC), moving with the mock clock
EPOCH = {"s": 1795000000}  # set by the tools to the moment wanted
_time.time = lambda: EPOCH["s"] + clock["ms"] // 1000
tz = types.ModuleType("timezones")
tz.utc_offset = lambda now: 0  # minutes: the tools give local time directly
sys.modules["timezones"] = tz


# the firmware's fetch module, for the CheerLights option: answers at once with the colour
# named in CHEER (or the CHEER environment variable)
CHEER = {"name": os.environ.get("CHEER", "red")}
fetch = types.ModuleType("fetch")


class AsyncFetch:
    DONE = 2
    ERROR = 3

    def __init__(self, host, use_tls=True, timeout=10, **kw):
        self.ok = self.err = None

    def on_complete(self, fn):
        self.ok = fn

    def on_error(self, fn):
        self.err = fn

    def fetch(self, path, interval=0):
        pass

    def update(self):
        self.ok(self)
        return self.DONE

    def reset(self):
        pass

    def to_json(self):
        return {"feeds": [{"field1": CHEER["name"]}]}


fetch.AsyncFetch = AsyncFetch
sys.modules["fetch"] = fetch
