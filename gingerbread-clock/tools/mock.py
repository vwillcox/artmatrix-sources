"""Just enough of the Art Matrix for Gingerbread Clock to run on this computer: pictures
(premultiplied RGBA, as on the board) with blit, load_into (JPEG) and image.load (PNG),
the ticks clock and the real-time clock, timezones (UTC), plugin_config, micropython.native
and a pretend CheerLights feed (fetch.AsyncFetch) that answers with COLOURS in turn.
"""
import builtins
import importlib.abc
import importlib.util
import io
import json
import os
import sys
import time as _time
import types

import numpy as np
from PIL import Image

clock = {"ms": 0, "epoch": 1765000000}
_time.ticks_ms = lambda: clock["ms"]
_time.ticks_us = lambda: clock["ms"] * 1000
_time.ticks_diff = lambda a, b: a - b
_time.ticks_add = lambda a, b: a + b
_time.time = lambda: clock["epoch"] + clock["ms"] // 1000

tz = types.ModuleType("timezones")
tz.utc_offset = lambda now: 0
sys.modules["timezones"] = tz

micropython = types.ModuleType("micropython")
micropython.native = lambda f: f
micropython.viper = lambda f: f
micropython.const = lambda v: v
sys.modules["micropython"] = micropython

SETTINGS = {}
pc = types.ModuleType("plugin_config")
pc.plugin_config = lambda name, defaults: {**defaults, **SETTINGS}
sys.modules["plugin_config"] = pc


class Colour:
    def __init__(self, r, g, b, a=255):
        self.rgba = (r, g, b, a)


class color:
    rgb = staticmethod(lambda r, g, b, a=255: Colour(r, g, b, a))


color.black = Colour(0, 0, 0)


class rect:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = int(x), int(y), int(w), int(h)


class image(bytearray):
    def __init__(self, w, h, buf=None):
        super().__init__(bytes(buf) if buf is not None else w * h * 4)
        self.width, self.height = w, h
        self.px = np.frombuffer(self, np.uint8).reshape(h, w, 4)
        self.pen = color.black
        self.blits = 0

    @staticmethod
    def load(data):
        im = Image.open(io.BytesIO(bytes(data))).convert("RGBA")
        a = np.asarray(im).astype(np.uint16)
        a[..., :3] = a[..., :3] * a[..., 3:4] // 255
        out = image(im.width, im.height)
        out.px[:] = a.astype(np.uint8)
        return out

    def load_into(self, data):
        im = Image.open(io.BytesIO(bytes(data))).convert("RGBA")
        self.px[:] = np.asarray(im)

    def _over(self, src, sx, sy, w, h, dx, dy):
        self.blits += 1
        if dx < 0:
            sx, w, dx = sx - dx, w + dx, 0
        if dy < 0:
            sy, h, dy = sy - dy, h + dy, 0
        w = min(w, self.width - dx, src.width - sx)
        h = min(h, self.height - dy, src.height - sy)
        if w <= 0 or h <= 0:
            return
        s = src.px[sy:sy + h, sx:sx + w].astype(np.uint16)
        d = self.px[dy:dy + h, dx:dx + w].astype(np.uint16)
        k = 255 - s[..., 3:4]
        self.px[dy:dy + h, dx:dx + w] = np.minimum(255, s + (d * k + 127) // 255).astype(np.uint8)

    def blit(self, src, a, b):
        if isinstance(a, rect):
            self._over(src, a.x, a.y, a.w, a.h, b.x, b.y)
        else:
            self._over(src, 0, 0, src.width, src.height, int(a), int(b))

    def clear(self):
        self.rectangle(0, 0, self.width, self.height)

    def rectangle(self, x, y, w, h):
        r, g, b, a = self.pen.rgba
        fill = np.zeros((1, 1, 4), np.uint16) + np.array([r * a // 255, g * a // 255, b * a // 255, a], np.uint16)
        x0, y0, x1, y1 = max(0, x), max(0, y), min(self.width, x + w), min(self.height, y + h)
        if x1 > x0 and y1 > y0:
            d = self.px[y0:y1, x0:x1].astype(np.uint16)
            self.px[y0:y1, x0:x1] = (fill + d * (255 - a) // 255).astype(np.uint8)


builtins.image = image
builtins.rect = rect
builtins.color = color
screen = builtins.screen = image(128, 128)

# a pretend CheerLights feed: each poll answers with the next colour in COLOURS
COLOURS = ["red", "green", "blue"]
polls = {"n": 0}
fetch = types.ModuleType("fetch")


class AsyncFetch:
    IDLE, BUSY, DONE, ERROR = 0, 1, 2, 3

    def __init__(self, host, use_tls=True, timeout=10, **kw):
        self.state = self.IDLE

    def on_complete(self, f):
        self.done = f

    def on_error(self, f):
        self.err = f

    def reset(self):
        self.state = self.IDLE

    def fetch(self, path, interval=0):
        self.state = self.BUSY
        self.frames = 3

    def update(self):
        if self.state == self.BUSY:
            self.frames -= 1
            if self.frames <= 0:
                name = COLOURS[polls["n"] % len(COLOURS)]
                polls["n"] += 1
                self.body = json.dumps({"feeds": [{"entry_id": polls["n"], "field1": name}]})
                self.state = self.DONE
                self.done(self)
        return self.state

    def to_json(self):
        return json.loads(self.body)


fetch.AsyncFetch = AsyncFetch
sys.modules["fetch"] = fetch


class PathFinder(importlib.abc.MetaPathFinder):
    # the board imports a plugin's modules by path: __import__(HERE + "/cheer")
    def find_spec(self, fullname, path, target=None):
        if fullname.startswith("/") and os.path.exists(fullname + ".py"):
            return importlib.util.spec_from_file_location(fullname, fullname + ".py")
        return None


sys.meta_path.insert(0, PathFinder())


def load_plugin(folder):
    # imported as the board does, by its folder's path, so __name__ + "/art.bin" works (and
    # __name__ + "/cheer" imports: no ".." in it, which Python would read as packages)
    name = os.path.abspath(str(folder))
    spec = importlib.util.spec_from_file_location(name, name + "/__init__.py", submodule_search_locations=[name])
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def snapshot():
    return Image.fromarray(screen.px[..., :3].copy())

import traceback  # noqa: E402

sys.print_exception = lambda e, f=sys.stdout: traceback.print_exception(e, file=f)
