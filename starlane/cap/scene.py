# Flies a commander in the real game code on the board, draws camera shots with view.py,
# and times the simulation step and each part of a frame. Frames go to cap/out/scene_*.raw.
# Nothing is written to the board's storage.
import time
import math
import random
import gc

R = "/remote/starlane/"
t0 = time.ticks_ms()
galaxy = __import__(R + "galaxy")
market = __import__(R + "market")
ships = __import__(R + "ships")
hulls = __import__(R + "hulls")
space = __import__(R + "space")
career = __import__(R + "career")
wire = __import__(R + "wire")
view = __import__(R + "view")
print("imports %d ms, free %d kB" % (time.ticks_diff(time.ticks_ms(), t0), gc.mem_free() // 1024))
random.seed(2)
market.setup(galaxy)
career.setup(galaxy, market, ships)
space.S, space.H, space.G = ships, hulls, galaxy
view.setup(wire, hulls, space, ships, galaxy)
t0 = time.ticks_ms()
c = career.Career("Board", "trader", "capable")
space.CAREER = c
w = space.World()
pilot = space.Pilot("capable", "trader")
w.enter(c.here(), pilot, arriving=False)
v = view.View()
cam = view.Camera()
plan = c.visit(c.here())
dest = plan["dest"]
print("career + visit %d ms" % time.ticks_diff(time.ticks_ms(), t0))
frame = bytearray(128 * 128 * 4)
n = [0]


def fly(until, limit=60.0):
    t = 0.0
    steps = 0
    t1 = time.ticks_us()
    while t < limit:
        w.step(1 / 30)
        t += 1 / 30
        steps += 1
        w.events = []
        if w.jump_ready:
            c.jumped(dest)
            w.enter(dest, pilot, arriving=True)
        if until():
            break
    us = time.ticks_diff(time.ticks_us(), t1)
    print("  flew %.1f s game in %d steps, %.2f ms a step, %d bodies" % (t, steps, us / 1000 / max(1, steps), len(w.bodies)))


def snap(name, setup):
    cam.cockpit = False
    hud = setup()
    gc.collect()
    v.draw(screen, w, cam, height=view.VIEW_H if hud else 128, hud=hud, pilot=pilot)  # warm: build models
    v.marks = {}
    t1 = time.ticks_us()
    for _ in range(3):
        v.draw(screen, w, cam, height=view.VIEW_H if hud else 128, hud=hud, pilot=pilot)
    ms = time.ticks_diff(time.ticks_us(), t1) / 3000
    print("   ", " ".join("%s %.1f" % (k, us / 3000) for k, us in v.marks.items()))
    v.marks = None
    frame[:] = memoryview(screen)
    with open("/remote/cap/out/scene_%02d_%s.raw" % (n[0], name), "wb") as fh:
        fh.write(frame)
    n[0] += 1
    print("%-14s draw %.1f ms" % (name, ms))


def cockpit():
    cam.ride(w.player)
    cam.cockpit = True
    return True


def chase():
    p = w.player
    t = pilot.fighting or p
    cam.look(p.x - p.fx * 60 + p.ux * 18, p.y - p.fy * 60 + p.uy * 18, p.z - p.fz * 60 + p.uz * 18,
             t.x + p.fx * 100, t.y + p.fy * 100, t.z + p.fz * 100, p.ux, p.uy, p.uz)
    return False


def wide():
    fx, fy, fz = w.front
    cam.look(fx * 700 + 250, fy * 700 + 160, fz * 700 + 120, 0, 0, 0)
    return False


w.launch(c)
p = w.player
fly(lambda: w.phase == space.DEPART and w.phase_time > 2.0)
snap("depart_chase", chase)
snap("station_wide", wide)
fly(lambda: w.phase in (space.ARRIVE, space.TRAVEL), limit=90)
snap("arrive", cockpit)
w.encounter("pirates")
p.hull_max = p.hull = 5000.0
fly(lambda: pilot.fighting is not None and math.sqrt(p.dist2(pilot.fighting)) < 600, limit=30)
fly(lambda: w.beams and pilot.fighting is not None and p.ahead(pilot.fighting)[1] < 0.25, limit=20)
snap("fight_cockpit", cockpit)
snap("fight_chase", chase)
fly(lambda: w.rings, limit=40)
fly(lambda: False, limit=0.3)
snap("blast", chase)
# jump to the station's doorstep
fx, fy, fz = w.front
p.x, p.y, p.z = fx * 1500 + 300, fy * 1500 - 200, fz * 1500
p.face(-p.x, -p.y, -p.z)
p.speed = 200
w.bodies = [b for b in w.bodies if b.role not in (space.PIRATE, space.HUNTER, space.ALIEN)]
w.set_phase(space.APPROACH)
w.schedule = []
fly(lambda: w.phase == space.ALIGN, limit=20)
snap("approach", cockpit)
fly(lambda: w.phase == space.ENTER and w.phase_time > 3, limit=30)
snap("enter", cockpit)
t1 = time.ticks_us()
v.hyperspace(screen, 1.3)
print("hyperspace draw %.1f ms" % (time.ticks_diff(time.ticks_us(), t1) / 1000))
frame[:] = memoryview(screen)
with open("/remote/cap/out/scene_%02d_hyper.raw" % n[0], "wb") as fh:
    fh.write(frame)
print("free %d kB" % (gc.mem_free() // 1024))
print("CAPTURE DONE")
