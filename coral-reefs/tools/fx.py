"""Light in the water, as looping frames of white with alpha for the board to lay over
the scene: the dancing caustic net on the sand, and the bright, rippling underside
of the surface. Each loop is seamless, so the board can play it round and round and
blend between frames.
"""

import math

import numpy as np
from PIL import Image

FRAMES = 16
SS = 3  # worked out this many times finer, then averaged


def caustic_field(x, y, phase):
    # the well-known tileable water caustic, with whole-number speeds so it loops
    tau = 2 * math.pi
    p_x = np.mod(x * tau, tau) - 250.0
    p_y = np.mod(y * tau, tau) - 250.0
    i_x, i_y = p_x.copy(), p_y.copy()
    c = np.ones_like(x)
    inten = 0.005
    speeds = (-2, -1, 1, 1, 2)
    for m in speeds:
        t = phase * m
        n_x = p_x + np.cos(t - i_x) + np.sin(t + i_y)
        n_y = p_y + np.sin(t - i_y) + np.cos(t + i_x)
        i_x, i_y = n_x, n_y
        c = c + 1.0 / np.hypot(p_x / (np.sin(i_x + t) / inten), p_y / (np.cos(i_y + t) / inten))
    c = c / len(speeds)
    c = 1.17 - np.power(np.abs(c), 1.4)
    return np.power(np.abs(c), 8.0)


def caustics(w=128, h=24):
    # the sand is seen at a slant, so the net is squashed top to bottom and finer
    # further away (higher up)
    frames = []
    ys, xs = np.mgrid[0:h * SS, 0:w * SS]
    y = (ys + 0.5) / SS
    x = (xs + 0.5) / SS
    depth = y / h                          # 0 far (top) .. 1 near (bottom)
    scale = 1.0 / (26 + 14 * depth)        # pattern cells, in px
    u = x * scale
    v = (y * 2.4) * scale + 0.3
    for k in range(FRAMES):
        phase = 2 * math.pi * k / FRAMES
        field = caustic_field(u, v, phase)
        field = np.clip(field * 1.3, 0, 1)
        # fade in from the far edge, where the sand meets the reef
        fade = np.clip(depth * 3, 0, 1) * (0.55 + 0.45 * depth)
        a = field * fade
        a = a.reshape(h, SS, w, SS).mean(axis=(1, 3))
        frames.append(a)
    return [image_of(a * 150, (225, 255, 245)) for a in frames]


def surface(w=128, h=9):
    # the water's skin seen from below: bright, broken ripples that fade downward
    frames = []
    ys, xs = np.mgrid[0:h * SS, 0:w * SS]
    y = (ys + 0.5) / SS
    x = (xs + 0.5) / SS
    for k in range(FRAMES):
        phase = 2 * math.pi * k / FRAMES
        field = caustic_field(x / 40.0, y / 7.0 + 0.1, phase)
        fall = np.clip(1 - y / h, 0, 1) ** 1.6
        a = np.clip(field * 1.6, 0, 1) * fall + 0.25 * fall ** 3
        a = a.reshape(h, SS, w, SS).mean(axis=(1, 3))
        frames.append(a)
    return [image_of(np.clip(a, 0, 1) * 200, (235, 255, 255)) for a in frames]


def image_of(alpha, rgb):
    h, w = alpha.shape
    out = np.zeros((h, w, 4), np.uint8)
    out[..., 0], out[..., 1], out[..., 2] = rgb
    out[..., 3] = np.clip(np.round(alpha), 0, 255).astype(np.uint8)
    out[..., 3][out[..., 3] < 6] = 0
    return Image.fromarray(out, "RGBA")
