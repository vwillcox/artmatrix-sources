# Times the ways of drawing a wireframe on the board: many short lines one call at a
# time, batched, as stroked shapes, with antialiasing, plus vertex projection and a glow.
# Saves two frames to cap/out. Nothing is written to the board's storage.
import time
import math
import random
from array import array
import pico3d

V, M = pico3d.vec3, pico3d.mat4


def ms(t):
    return time.ticks_diff(time.ticks_us(), t) / 1000


random.seed(5)
segs = []
for _ in range(60):
    x, y = random.uniform(10, 118), random.uniform(10, 118)
    a, l = random.uniform(0, 6.28), random.uniform(8, 28)
    segs.append((x, y, x + math.cos(a) * l, y + math.sin(a) * l))
green = color.rgb(60, 255, 110)


def clear():
    screen.pen = color.black
    screen.clear()
    screen.pen = green


def run(label, job, n=10):
    clear()
    t = time.ticks_us()
    for _ in range(n):
        job()
    print("%-44s %6.2f ms" % (label, ms(t) / n))


run("60 x screen.line", lambda: [screen.line(a, b, c, d) for a, b, c, d in segs])
cmds = [("line", a, b, c, d) for a, b, c, d in segs]
run("batch of 60 prebuilt", lambda: screen.batch(cmds))
run("build list + batch", lambda: screen.batch([("line", a, b, c, d) for a, b, c, d in segs]))
flat = array("f")
for a, b, c, d in segs:
    flat.extend((a, b, c, d))


screen.antialias = image.OFF
clear()
screen.batch(cmds)
with open("/remote/cap/out/lines_plain.raw", "wb") as f:
    f.write(bytes(memoryview(screen)))
t = time.ticks_us()
for _ in range(5):
    screen.bloom(100, 200, 2.0)
print("%-44s %6.2f ms" % ("bloom on lines", ms(t) / 5))
with open("/remote/cap/out/lines_bloom.raw", "wb") as f:
    f.write(bytes(memoryview(screen)))

# projecting 30 vertices
pts = [(random.uniform(-10, 10), random.uniform(-5, 5), random.uniform(-15, 15)) for _ in range(30)]
vp = M.perspective(60, 1, 1, 5000) * M.look_at(V(0, 0, 80), V(0, 0, 0), V(0, 1, 0))
model = M().translate(5, 2, -10).rotate_y(30).rotate_x(10)
mvp = vp * model


def by_project():
    out = []
    for x, y, z in pts:
        p = mvp.project(V(x, y, z))
        out.append((64 + p.x * 64, 64 - p.y * 64))
    return out


run("30 vertices via mat4.project", by_project)
rx, ry, rz, ux, uy, uz, fx, fy, fz = 0.9, 0.1, 0.4, -0.1, 0.99, 0.05, -0.4, 0.0, 0.91
px, py, pz = 5.0, 2.0, -90.0


def by_hand():
    out = []
    for x, y, z in pts:
        cx = px + x * rx + y * ux + z * fx
        cy = py + x * ry + y * uy + z * fy
        cz = pz + x * rz + y * uz + z * fz
        if cz < -1:
            out.append((64 - 110 * cx / cz, 64 + 110 * cy / cz))
    return out


run("30 vertices by hand in Python", by_hand)


@micropython.native
def by_native(pts, out):
    out.clear()
    for x, y, z in pts:
        cx = px + x * rx + y * ux + z * fx
        cy = py + x * ry + y * uy + z * fy
        cz = pz + x * rz + y * uz + z * fz
        if cz < -1:
            out.append((64 - 110 * cx / cz, 64 + 110 * cy / cz))


out = []
run("30 vertices by hand, @native", lambda: by_native(pts, out))
print("CAPTURE DONE")
