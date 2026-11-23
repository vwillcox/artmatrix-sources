"""A small drawing surface for making sprites: shapes are drawn S times larger than
the sprite, then averaged down, so every edge comes out smooth.

Colour is kept premultiplied by alpha while drawing, the way the board keeps it,
and written out plain in the PNG (the board premultiplies again when it loads one).
"""

import math

import numpy as np
from PIL import Image, ImageDraw

S = 8  # drawn this many times larger than the sprite


class Canvas:
    def __init__(self, w, h):
        # w, h in sprite pixels. drawing coordinates are in sprite pixels too
        self.w, self.h = w, h
        self.W, self.H = w * S, h * S
        self.rgb = np.zeros((self.H, self.W, 3), np.float32)
        self.a = np.zeros((self.H, self.W), np.float32)
        ys, xs = np.mgrid[0:self.H, 0:self.W]
        # each big pixel's centre, in sprite pixels
        self.X = (xs + 0.5) / S
        self.Y = (ys + 0.5) / S

    # masks: float arrays 0..1 the size of the big canvas

    def blank(self):
        return np.zeros((self.H, self.W), np.float32)

    def poly(self, points):
        im = Image.new("L", (self.W, self.H), 0)
        if len(points) >= 3:
            ImageDraw.Draw(im).polygon([(x * S, y * S) for x, y in points], fill=255)
        return np.asarray(im, np.float32) / 255

    def ellipse(self, cx, cy, rx, ry):
        return (((self.X - cx) / max(rx, 1e-6)) ** 2 + ((self.Y - cy) / max(ry, 1e-6)) ** 2 <= 1).astype(np.float32)

    def circle(self, cx, cy, r):
        return self.ellipse(cx, cy, r, r)

    def line(self, points, width):
        # a thick polyline with round joints and ends
        im = Image.new("L", (self.W, self.H), 0)
        d = ImageDraw.Draw(im)
        pts = [(x * S, y * S) for x, y in points]
        wpx = max(1, int(round(width * S)))
        if len(pts) > 1:
            d.line(pts, fill=255, width=wpx)
        r = width * S / 2
        for x, y in pts:
            d.ellipse((x - r, y - r, x + r, y + r), fill=255)
        return np.asarray(im, np.float32) / 255

    def tapered(self, points, w0, w1):
        # a polyline whose width goes from w0 to w1 along it
        m = self.blank()
        n = len(points) - 1
        for i in range(n):
            wa = w0 + (w1 - w0) * i / n
            wb = w0 + (w1 - w0) * (i + 1) / n
            (x0, y0), (x1, y1) = points[i], points[i + 1]
            dx, dy = x1 - x0, y1 - y0
            L = math.hypot(dx, dy) or 1e-6
            nx, ny = -dy / L, dx / L
            quad = [(x0 + nx * wa / 2, y0 + ny * wa / 2), (x1 + nx * wb / 2, y1 + ny * wb / 2),
                    (x1 - nx * wb / 2, y1 - ny * wb / 2), (x0 - nx * wa / 2, y0 - ny * wa / 2)]
            m = np.maximum(m, self.poly(quad))
            m = np.maximum(m, self.circle(x1, y1, wb / 2))
        m = np.maximum(m, self.circle(points[0][0], points[0][1], w0 / 2))
        return m

    def shift(self, m, dx, dy):
        # a mask moved by dx, dy sprite pixels
        ox, oy = int(round(dx * S)), int(round(dy * S))
        out = np.zeros_like(m)
        h, w = m.shape
        xs0, xs1 = max(0, -ox), min(w, w - ox)
        ys0, ys1 = max(0, -oy), min(h, h - oy)
        out[ys0 + oy:ys1 + oy, xs0 + ox:xs1 + ox] = m[ys0:ys1, xs0:xs1]
        return out

    def grow(self, m, r):
        # a mask made r sprite pixels bigger all round
        out = m.copy()
        steps = max(1, int(round(r * S)))
        for i in range(8):
            ang = i * math.pi / 4
            out = np.maximum(out, self.shift(m, math.cos(ang) * steps / S, math.sin(ang) * steps / S))
        return out

    def vgrad(self, y0, y1):
        # 0 at y0 rising to 1 at y1
        return np.clip((self.Y - y0) / (y1 - y0), 0, 1)

    def hgrad(self, x0, x1):
        return np.clip((self.X - x0) / (x1 - x0), 0, 1)

    def noise(self, seed, scale=1.0):
        # blocky noise in 0..1, blocks scale sprite px wide
        rng = np.random.default_rng(seed)
        bw = max(1, int(round(scale * S)))
        small = rng.random((self.H // bw + 2, self.W // bw + 2)).astype(np.float32)
        big = np.kron(small, np.ones((bw, bw), np.float32))
        return big[:self.H, :self.W]

    # painting

    def paint(self, mask, rgb, opacity=1.0):
        # colour rgb (0-255) over what's there, where mask is
        k = np.clip(mask * opacity, 0, 1)
        c = np.array(rgb[:3], np.float32) / 255
        self.rgb = self.rgb * (1 - k[..., None]) + c * k[..., None]
        self.a = self.a * (1 - k) + k

    def tint(self, mask, rgb, opacity=1.0):
        # recolour toward rgb where already drawn, without adding coverage
        k = np.clip(mask * opacity, 0, 1) * self.a
        c = np.array(rgb[:3], np.float32) / 255
        self.rgb = self.rgb * (1 - k[..., None]) + c * k[..., None] * 1

    def shade(self, mask, amount):
        # darken (amount < 0) or lighten (amount > 0) where mask is, on what's drawn
        k = np.clip(mask, 0, 1)[..., None]
        if amount < 0:
            self.rgb = self.rgb * (1 + amount * k)
        else:
            self.rgb = self.rgb + (self.a[..., None] - self.rgb) * amount * k

    def emboss(self, mask, light=0.35, dark=0.35, d=0.6):
        # light from above: the top edge of mask lighter, the lower edge darker
        top = np.clip(mask - self.shift(mask, 0, d), 0, 1)
        bottom = np.clip(mask - self.shift(mask, 0, -d), 0, 1)
        self.shade(top, light)
        self.shade(bottom, -dark)

    def outline(self, mask, rgb, width=0.6, opacity=0.8):
        # a rim of rgb around mask, under what's drawn
        ring = np.clip(self.grow(mask, width) - mask, 0, 1) * opacity
        c = np.array(rgb[:3], np.float32) / 255
        k = ring * (1 - self.a)
        self.rgb = self.rgb + c * k[..., None]
        self.a = self.a + k

    def image(self):
        # averaged down to sprite size, as a plain (not premultiplied) RGBA image
        h, w = self.h, self.w
        rgb = self.rgb.reshape(h, S, w, S, 3).mean(axis=(1, 3))
        a = self.a.reshape(h, S, w, S).mean(axis=(1, 3))
        safe = np.where(a > 1e-4, a, 1)
        plain = np.clip(rgb / safe[..., None], 0, 1)
        out = np.dstack([plain * 255, a * 255])
        # drop the faintest fringe, the LEDs can't show it and it costs blending
        out[..., 3] = np.where(out[..., 3] < 10, 0, out[..., 3])
        return Image.fromarray(np.round(out).astype(np.uint8), "RGBA")


def mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def lighter(c, t):
    return mix(c, (255, 255, 255), t)


def darker(c, t):
    return mix(c, (0, 0, 0), t)
