# Draws each design in 3D with pico3d on the board, lit by a sun, and saves the frames
# to cap/out/*.raw (RGBA 128x128). Nothing is written to the board's storage.
import time
import random
from array import array
import pico3d

ships = __import__("/remote/starlane/ships")
hulls = __import__("/remote/starlane/hulls")
V, M = pico3d.vec3, pico3d.mat4

pico3d.engine.cores(2)
view = pico3d.surface(screen)
sun = pico3d.light(direction=V(0.55, -0.45, -0.7), color=color.rgb(255, 244, 225), ambient=color.rgb(38, 40, 54))
lit = pico3d.material(color=color.rgb(255, 255, 255), shading=pico3d.material.FLAT)
glow = pico3d.material(color=color.rgb(255, 255, 255), shading=pico3d.material.UNLIT)

random.seed(3)
stars = [(random.randrange(128), random.randrange(128), random.randrange(60, 255)) for _ in range(70)]

shots = (("wren", 150, -22), ("heron", 140, -20), ("kestrel", 215, -25), ("dray", 145, -18),
         ("shrike", 205, -28), ("gadfly", 150, -25), ("lancer", 145, -22), ("bulwark", 130, -16),
         ("hollower", 160, -20), ("station", 200, -28), ("canister", 140, -30), ("rock1", 120, -20))
frame = bytearray(128 * 128 * 4)
for name, yaw, pitch in shots:
    hull = hulls.HULLS[name]
    body, lights = ships.build_meshes(pico3d, array, hull)
    r = hull["r"]
    proj = M.perspective(50, 1.0, r * 0.3, r * 8)
    cam = M.look_at(V(0, 0, r * 2.5), V(0, 0, 0), V(0, 1, 0))
    vp = proj * cam
    model = M().rotate_x(-pitch).rotate_y(yaw)
    screen.pen = color.black
    screen.clear()
    for x, y, b in stars:
        screen.pen = color.rgb(b, b, b)
        screen.put(x, y)
    t = time.ticks_us()
    view.clear_depth()
    view.render(body, model, vp, lit, sun)
    if lights:
        view.render(lights, model, vp, glow)
    spent = time.ticks_diff(time.ticks_us(), t) / 1000
    screen.font = rom_font.sins
    screen.pen = color.rgb(200, 210, 230)
    screen.text(ships.TYPES[name][0] if name in ships.TYPES else name, 2, 114)
    frame[:] = memoryview(screen)
    with open("/remote/cap/out/hangar_%s.raw" % name, "wb") as f:
        f.write(frame)
    print("%-9s %.2f ms" % (name, spent))
print("CAPTURE DONE")
