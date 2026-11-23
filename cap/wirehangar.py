# Draws each design as a green wireframe on the board with wire.draw(), times it, and
# saves frames to cap/out/wire_*.raw. Nothing is written to the board's storage.
import time
import math
import random

wire = __import__("/remote/starlane/wire")
hulls = __import__("/remote/starlane/hulls")
ships = __import__("/remote/starlane/ships")


def basis(yaw, pitch, roll):
    a, b, c = math.radians(yaw), math.radians(pitch), math.radians(roll)
    ca, sa, cb, sb, cc, sc = math.cos(a), math.sin(a), math.cos(b), math.sin(b), math.cos(c), math.sin(c)
    f = (-sa * cb, sb, -ca * cb)
    u = (-ca * sc + sa * sb * cc, cb * cc, sa * sc + ca * sb * cc)
    r = (ca * cc + sa * sb * sc, cb * sc, -sa * cc + ca * sb * sc)
    return r, u, f


wire.frame(128, 128)
wire.colours(wire.ink(90, 255, 130), wire.ink(24, 120, 56))
sun = (-0.45, 0.55, 0.7)
n = math.sqrt(sum(c * c for c in sun))
sun = tuple(c / n for c in sun)
random.seed(3)
stars = [(random.randrange(128), random.randrange(110), random.randrange(40, 140)) for _ in range(50)]
green = color.rgb(90, 255, 130)

shots = (("wren", 150, 20, 15), ("heron", 140, 18, -10), ("kestrel", 215, 25, 20), ("dray", 145, 15, 0),
         ("shrike", 205, 28, -25), ("gadfly", 150, 25, 10), ("lancer", 145, 20, 15), ("bulwark", 130, 14, 5),
         ("hollower", 160, 20, 30), ("station", 200, 28, 0), ("canister", 140, 30, 10), ("rock1", 120, 20, 0))
packed = {}
t = time.ticks_us()
for name, _, _, _ in shots:
    packed[name] = wire.pack(hulls.HULLS[name])
print("packing all %.1f ms" % (time.ticks_diff(time.ticks_us(), t) / 1000))

frame = bytearray(128 * 128 * 4)
for k, (name, yaw, pitch, roll) in enumerate(shots):
    hull = hulls.HULLS[name]
    g = packed[name]
    r, u, f = basis(yaw, pitch, roll)
    eye = (0.0, 0.0, hull["r"] * 2.7)
    screen.pen = color.black
    screen.clear()
    for x, y, b in stars:
        screen.pen = color.rgb(b // 4, b, b // 3)
        screen.put(x, y)
    t = time.ticks_us()
    for _ in range(10):
        wire.place((0.0, 0.0, 0.0), r, u, f, eye, (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, -1.0), sun)
        lines = wire.draw(screen, g, wire.params, wire.work)
    spent = time.ticks_diff(time.ticks_us(), t) / 10000
    if k % 4 == 3:
        screen.bloom(90, 170, 2.0)
    screen.font = rom_font.sins
    screen.pen = green
    label = ships.TYPES[name][0] if name in ships.TYPES else name
    screen.text(label, 2, 114)
    frame[:] = memoryview(screen)
    with open("/remote/cap/out/wire_%02d_%s.raw" % (k, name), "wb") as fh:
        fh.write(frame)
    print("%-9s %3d lines %.3f ms" % (name, lines, spent))
print("CAPTURE DONE")
