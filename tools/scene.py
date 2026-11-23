"""Renders Starlane camera shots on this computer (via tools/mock.py) to previews/pc_*.png
and a contact sheet, by flying a commander in the simulation until each moment comes up.

    uv run --with pillow --with numpy python tools/scene.py [seed]
"""
import math
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / "starlane"))
import mock  # noqa: E402,F401  (sets up screen, color, micropython)
import galaxy, market, ships, hulls, space, career, wire, view  # noqa: E402,E401

seed = int(sys.argv[1]) if len(sys.argv) > 1 else 2
random.seed(seed)
market.setup(galaxy)
career.setup(galaxy, market, ships)
space.S, space.H, space.G = ships, hulls, galaxy
view.setup(wire, hulls, space, ships, galaxy)
c = career.Career("Pc", "trader", "capable")
space.CAREER = c
w = space.World()
pilot = space.Pilot("capable", "trader")
w.enter(c.here(), pilot, arriving=False)
v = view.View()
cam = view.Camera()
out = ROOT / "previews"
shots = []


def snap(name, setup, **kw):
    cam.cockpit = False
    cam.focal = view.FOCAL
    hud = setup()
    v.draw(screen, w, cam, height=view.VIEW_H if hud else 128, hud=hud, pilot=pilot, **kw)
    path = out / ("pc_%02d_%s.png" % (len(shots), name))
    mock.save(str(path))
    shots.append(path)
    print("saved", path.name)


def fly(until, limit=600, dest=None):
    t = 0.0
    while t < limit:
        w.step(1 / 30)
        t += 1 / 30
        w.events = []
        if w.jump_ready and dest is not None:
            c.jumped(dest)
            w.enter(dest, pilot, arriving=True)
        if until():
            return True
        if w.phase in (space.DOCKED, space.LOST):
            return False
    return False


plan = c.visit(c.here())
dest = plan["dest"]
w.launch(c)
p = w.player
fly(lambda: w.phase_time > 1.5)


def launch_cockpit():
    cam.ride(p)
    cam.cockpit = True
    return True


snap("launch", launch_cockpit)
fly(lambda: w.phase == space.DEPART and w.phase_time > 2.5)


def depart_chase():
    cam.look(p.x - p.fx * 70 + p.ux * 22 + p.rx * 18, p.y - p.fy * 70 + p.uy * 22 + p.ry * 18,
             p.z - p.fz * 70 + p.uz * 22 + p.rz * 18, p.x + p.fx * 200, p.y + p.fy * 200, p.z + p.fz * 200,
             p.ux, p.uy, p.uz)
    return False


snap("depart_chase", depart_chase)


def station_wide():
    fx, fy, fz = w.front
    cam.look(fx * 700 + 250, fy * 700 + 160, fz * 700 + 120, 0, 0, 0)
    return False


snap("station_wide", station_wide)
snap("hyper", lambda: False)
v.hyperspace(screen, 1.3)
mock.save(str(shots[-1]))
fly(lambda: w.phase in (space.ARRIVE, space.TRAVEL), dest=dest)
snap("arrive", launch_cockpit)
# wait for a fight, or force one
if not fly(lambda: pilot.fighting is not None and math.sqrt(p.dist2(pilot.fighting)) < 700, limit=60, dest=dest):
    w.encounter("pirates")
    fly(lambda: pilot.fighting is not None and math.sqrt(p.dist2(pilot.fighting)) < 600, limit=60)
fly(lambda: w.beams and pilot.fighting is not None and p.ahead(pilot.fighting)[1] < 0.2, limit=30)
snap("fight_cockpit", launch_cockpit)


def fight_chase():
    t = pilot.fighting or p
    cam.look(p.x - p.fx * 60 + p.ux * 18, p.y - p.fy * 60 + p.uy * 18, p.z - p.fz * 60 + p.uz * 18,
             t.x, t.y, t.z, p.ux, p.uy, p.uz)
    return False


snap("fight_chase", fight_chase)
fly(lambda: w.rings, limit=60)
fly(lambda: False, limit=0.15)
snap("blast", fight_chase)
fly(lambda: w.phase == space.APPROACH, limit=400)
fly(lambda: False, limit=4)
snap("approach", launch_cockpit)
fly(lambda: w.phase == space.ENTER and w.phase_time > 2, limit=60)
snap("enter", launch_cockpit)


def enter_side():
    fx, fy, fz = w.front
    (rx, ry, rz), (ux, uy, uz), _ = w.station_axes()
    cam.look(p.x + rx * 90 + fx * 60, p.y + ry * 90 + fy * 60, p.z + rz * 90 + fz * 60, p.x * 0.5, p.y * 0.5, p.z * 0.5)
    return False


snap("enter_side", enter_side)
# planets of every kind, from orbit
kinds = {}
for s in galaxy.around(0, 0, 200):
    kinds.setdefault(s.world, s)
for k in sorted(kinds)[:9]:
    w.system = kinds[k]
    w.planet_r = 5200.0 if k == 8 else 3000.0
    w.planet = (0.0, 0.0, -9000.0)
    w.sun = view.unit(0.7, 0.4, 0.3)
    w.bodies = []

    def orbit():
        cam.look(0, 0, 60000, 0, 0, -9000)
        cam.focal = view.FOCAL * 8
        return False
    snap("planet%d" % k, orbit)

from PIL import Image  # noqa: E402
ims = [Image.open(p) for p in shots]
cols = 4
rows = (len(ims) + cols - 1) // cols
W, Hh = ims[0].width, max(im.height for im in ims)
sheet = Image.new("RGB", (cols * (W + 6) + 6, rows * (Hh + 6) + 6), (40, 40, 40))
for i, im in enumerate(ims):
    sheet.paste(im, (6 + (i % cols) * (W + 6), 6 + (i // cols) * (Hh + 6)))
sheet.save(out / "pc_sheet.png")
print("sheet", out / "pc_sheet.png")
