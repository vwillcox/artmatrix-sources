"""The board's bleaching and dying recolour, for previews here. It must match
recolour() in the plugin's scene.py: the same integer steps on premultiplied colour.
"""
import numpy as np
from PIL import Image


def recolour(im, pale, dead):
    # pale and dead 0..256
    a = np.asarray(im, np.int64).copy()
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    # premultiply, the way the board holds a loaded png
    r, g, b = r * al // 255, g * al // 255, b * al // 255
    L = (r * 77 + g * 150 + b * 29) >> 8
    s = (al * 170 + L * 86) >> 8
    br, bg, bb = s * 240 >> 8, s * 246 >> 8, s * 252 >> 8
    s2 = (al * 80 + L * 176) >> 8
    h, w = al.shape
    idx = np.arange(h * w).reshape(h, w)
    speck = ((idx * 37 + (idx >> 3) * 11) & 7) == 0
    dr = np.where(speck, s2 * 95 >> 8, s2 * 125 >> 8)
    dg = np.where(speck, s2 * 125 >> 8, s2 * 115 >> 8)
    db = np.where(speck, s2 * 55 >> 8, s2 * 72 >> 8)
    r = r + ((br - r) * pale >> 8)
    g = g + ((bg - g) * pale >> 8)
    b = b + ((bb - b) * pale >> 8)
    r = r + ((dr - r) * dead >> 8)
    g = g + ((dg - g) * dead >> 8)
    b = b + ((db - b) * dead >> 8)
    safe = np.where(al > 0, al, 1)
    out = np.dstack([r * 255 // safe, g * 255 // safe, b * 255 // safe, al]).clip(0, 255).astype(np.uint8)
    return Image.fromarray(out, "RGBA")
