"""Enough of the Art Matrix's drawing calls, in numpy, to run the plugin on this
computer and see what it draws. Colour is premultiplied RGBA, as on the board.

Text is drawn with Pillow's own small font, so it's only roughly the board's; the
sizes measure_text reports match the board's fonts as measured there.
"""

import builtins
import importlib.abc
import importlib.util
import io
import json
import math
import os
import sys
import time as _time
import types

import numpy as np
from PIL import Image, ImageDraw, ImageFont

# the clock ------------------------------------------------------------------

clock = {"ms": 0}


def ticks_ms():
    return clock["ms"]


def ticks_us():
    return clock["ms"] * 1000


def ticks_diff(a, b):
    return a - b


def ticks_add(a, b):
    return a + b


_time.ticks_ms = ticks_ms
_time.ticks_us = ticks_us
_time.ticks_diff = ticks_diff
_time.ticks_add = ticks_add


# colours, brushes, shapes ---------------------------------------------------

class Colour:
    def __init__(self, r, g, b, a=255):
        self.rgba = (int(r), int(g), int(b), int(a))


class _color:
    @staticmethod
    def rgb(r, g, b, a=255):
        return Colour(r, g, b, a)


class Gradient:
    def __init__(self, x0, y0, x1, y1, stops):
        self.p0 = (x0, y0)
        self.p1 = (x1, y1)
        self.stops = [(s, c.rgba) for s, c in stops]

    def colours(self, h, w):
        ys, xs = np.mgrid[0:h, 0:w]
        dx, dy = self.p1[0] - self.p0[0], self.p1[1] - self.p0[1]
        L2 = dx * dx + dy * dy or 1
        t = np.clip(((xs + 0.5 - self.p0[0]) * dx + (ys + 0.5 - self.p0[1]) * dy) / L2, 0, 1)
        out = np.zeros((h, w, 4), np.float64)
        pos = [s for s, _ in self.stops]
        for ch in range(4):
            out[..., ch] = np.interp(t, pos, [c[ch] for _, c in self.stops])
        return out


class _brush:
    LINEAR = 0

    @staticmethod
    def gradient(kind, x0, y0, x1, y1, stops):
        return Gradient(x0, y0, x1, y1, stops)


class Shape:
    def __init__(self, kind, *args):
        self.kind = kind
        self.args = args


class _shape:
    @staticmethod
    def custom(points):
        return Shape("poly", [(p.x, p.y) for p in points])

    @staticmethod
    def line(x0, y0, x1, y1, w):
        return Shape("line", x0, y0, x1, y1, w)

    @staticmethod
    def rectangle(x, y, w, h):
        return Shape("poly", [(x, y), (x + w, y), (x + w, y + h), (x, y + h)])

    @staticmethod
    def rounded_rectangle(x, y, w, h, r):
        return Shape("rrect", x, y, w, h, r)

    @staticmethod
    def circle(x, y, r):
        return Shape("circle", x, y, r)


class vec2:
    def __init__(self, x, y):
        self.x, self.y = x, y


class rect:
    def __init__(self, x, y, w, h):
        self.x, self.y, self.w, self.h = x, y, w, h


class Font:
    def __init__(self, name, per_char, height):
        self.name, self.per_char, self.height = name, per_char, height


FONTS = {"sins": (95 / 18, 12), "smart": (114 / 18, 16), "winds": (81 / 18, 12), "nope": (124 / 18, 13)}
rom_font = types.SimpleNamespace(**{k: Font(k, *v) for k, v in FONTS.items()})
_PIL_FONT = ImageFont.load_default()


# pictures ---------------------------------------------------------------------

class Picture:
    OFF = 0
    X2 = 2
    X4 = 4

    def __init__(self, w, h):
        self.width, self.height = int(w), int(h)
        self.buf = bytearray(self.width * self.height * 4)
        self.alpha = 255
        self.pen = Colour(0, 0, 0)
        self.antialias = 0
        self.font = rom_font.sins

    @property
    def arr(self):
        return np.frombuffer(self.buf, np.uint8).reshape(self.height, self.width, 4)

    def __buffer__(self, flags):
        return memoryview(self.buf)

    @staticmethod
    def load(data):
        im = Image.open(io.BytesIO(bytes(data))).convert("RGBA")
        a = np.asarray(im).astype(np.uint32)
        out = Picture(im.width, im.height)
        pre = a.copy()
        for ch in range(3):
            pre[..., ch] = a[..., ch] * a[..., 3] // 255
        out.arr[:] = pre.astype(np.uint8)
        return out

    def _blend(self, src, x, y):
        # src: float premultiplied (h, w, 4) at x, y
        h, w = src.shape[:2]
        x0, y0 = max(0, x), max(0, y)
        x1, y1 = min(self.width, x + w), min(self.height, y + h)
        if x0 >= x1 or y0 >= y1:
            return
        s = src[y0 - y:y1 - y, x0 - x:x1 - x] * (self.alpha / 255)
        d = self.arr[y0:y1, x0:x1].astype(np.float64)
        out = s + d * (1 - s[..., 3:4] / 255)
        self.arr[y0:y1, x0:x1] = np.clip(np.round(out), 0, 255).astype(np.uint8)

    def _paint(self, mask, ox=0, oy=0):
        # fill mask (h, w floats 0..1, placed at ox, oy) with the pen
        h, w = mask.shape
        if isinstance(self.pen, Gradient):
            c = self.pen.colours(self.height, self.width)[max(0, oy):oy + h, max(0, ox):ox + w]
            full = np.zeros((h, w, 4))
            full[max(0, -oy):max(0, -oy) + c.shape[0], max(0, -ox):max(0, -ox) + c.shape[1]] = c
            c = full
        else:
            c = np.broadcast_to(np.array(self.pen.rgba, np.float64), (h, w, 4))
        pre = c.copy()
        pre[..., :3] = c[..., :3] * c[..., 3:4] / 255
        self._blend(pre * mask[..., None], ox, oy)

    def clear(self):
        self._paint(np.ones((self.height, self.width)))

    def rectangle(self, x, y, w, h):
        self._paint(np.ones((int(h), int(w))), int(x), int(y))

    def shape(self, s):
        ss = 4 if self.antialias else 1
        im = Image.new("L", (self.width * ss, self.height * ss), 0)
        d = ImageDraw.Draw(im)
        if s.kind == "poly":
            d.polygon([(x * ss, y * ss) for x, y in s.args[0]], fill=255)
        elif s.kind == "line":
            x0, y0, x1, y1, w = s.args
            d.line([(x0 * ss, y0 * ss), (x1 * ss, y1 * ss)], fill=255, width=max(1, int(w * ss)))
        elif s.kind == "rrect":
            x, y, w, h, r = s.args
            d.rounded_rectangle([x * ss, y * ss, (x + w) * ss - 1, (y + h) * ss - 1], r * ss, fill=255)
        elif s.kind == "circle":
            x, y, r = s.args
            d.ellipse([(x - r) * ss, (y - r) * ss, (x + r) * ss, (y + r) * ss], fill=255)
        m = np.asarray(im, np.float64) / 255
        if ss > 1:
            m = m.reshape(self.height, ss, self.width, ss).mean(axis=(1, 3))
        self._paint(m)

    def blit(self, src, a, b=None, c=None):
        s = src.arr.astype(np.float64)
        if isinstance(a, rect):
            sx, sy, sw, sh = int(a.x), int(a.y), int(a.w), int(a.h)
            part = s[sy:sy + sh, sx:sx + sw]
            dw, dh = int(b.w), int(b.h)
            if (dw, dh) != (sw, sh):
                ys = (np.arange(dh) * sh / dh).astype(int)
                xs = (np.arange(dw) * sw / dw).astype(int)
                part = part[ys][:, xs]
            self._blend(part, int(b.x), int(b.y))
            return
        if isinstance(a, vec2):
            x, y = a.x, a.y
        else:
            x, y = a, b
        self._blend(s, int(x), int(y))

    def measure_text(self, text, size):
        return (len(text) * self.font.per_char, self.font.height)

    def text(self, text, pos, size):
        w = int(len(text) * self.font.per_char) + 4
        h = self.font.height
        im = Image.new("L", (w, h + 4), 0)
        ImageDraw.Draw(im).text((0, 0), text, fill=255, font=_PIL_FONT)
        self._paint(np.asarray(im, np.float64) / 255, int(pos.x), int(pos.y))


# micropython ------------------------------------------------------------------

def viper(fn):
    hints = fn.__annotations__

    def wrapped(*args):
        out = []
        for name, value in zip(fn.__code__.co_varnames, args):
            kind = hints.get(name)
            if kind == "ptr8":
                value = memoryview(value).cast("B")
            elif kind == "ptr32":
                value = memoryview(value).cast("B").cast("I") if not isinstance(value, memoryview) or value.format != "i" else value
            out.append(value)
        return fn(*out)
    return wrapped


micropython = types.ModuleType("micropython")
micropython.viper = viper
micropython.native = lambda f: f
micropython.const = lambda v: v
sys.modules["micropython"] = micropython


# fetch --------------------------------------------------------------------------

TAILS = json.load(open(os.path.join(os.path.dirname(__file__), "tails.json")))


class AsyncFetch:
    def __init__(self, host, **kw):
        self.path = None
        self.done = True
        self.http_status = None
        self._ok = self._err = None

    def on_complete(self, f):
        self._ok = f

    def on_error(self, f):
        self._err = f

    def fetch(self, path, interval=None, headers=None):
        self.path = path
        self.done = False

    def update(self):
        if self.done or self.path is None:
            return
        station = self.path.rsplit("/", 1)[1][:-4]
        self.done = True
        if station in TAILS:
            self.http_status = 206
            self.body = memoryview(TAILS[station].encode())
        else:
            self.http_status = 404
            self.body = memoryview(b"")
        self._err(self)


fetch_module = types.ModuleType("fetch")
fetch_module.AsyncFetch = AsyncFetch
sys.modules["fetch"] = fetch_module

SETTINGS = {}
pc = types.ModuleType("plugin_config")


def plugin_config(name, defaults):
    out = dict(defaults)
    out.update(SETTINGS)
    return out


pc.plugin_config = plugin_config
sys.modules["plugin_config"] = pc


# builtins --------------------------------------------------------------------------

builtins.image = Picture
builtins.color = _color
builtins.brush = _brush
builtins.shape = _shape
builtins.vec2 = vec2
builtins.rect = rect
builtins.rom_font = rom_font
builtins.ptr8 = "ptr8"
builtins.ptr32 = "ptr32"
builtins.screen = Picture(128, 128)


# importing by path, the way the board does: __import__("/x/coral_reefs/scene") ---------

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


def save(path, picture=None, scale=4):
    picture = picture or builtins.screen
    a = picture.arr.astype(np.float64)
    al = np.maximum(a[..., 3:4], 1)
    rgb = np.clip(a[..., :3] * 255 / al, 0, 255) * (a[..., 3:4] > 0)
    im = Image.fromarray(np.dstack([rgb, np.full(a.shape[:2] + (1,), 255)]).astype(np.uint8), "RGBA").convert("RGB")
    im.resize((picture.width * scale, picture.height * scale), Image.NEAREST).save(path)
