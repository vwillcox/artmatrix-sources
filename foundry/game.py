# the game, with no drawing: a small maintenance robot works through the levels of an
# abandoned foundry, finding keys, opening doors and reaching each level's exit lift,
# while the rogue machines (spark drones, crusher drums, welding arms, press-walkers) try
# to scrap it. distances are in cells (one cell = one unit); x east, z south; yaw 0 faces
# east and turns towards south. the pilot (pilot.py) sets the controls each step
import math
import random

V = None  # vec.py
C = None  # cells.py


def setup(vec, cells):
    global V, C
    V, C = vec, cells


E_DRONE, E_DRUM, E_ARM, E_WALKER = 1, 2, 3, 4
I_KIT, I_CELL, I_KEY = 10, 11, 12
KIND_NAMES = {E_DRONE: "drone", E_DRUM: "drum", E_ARM: "arm", E_WALKER: "walker"}
START, PLAY, EXITING, DYING, OVER = range(5)
STATE_NAMES = ("start", "play", "exit", "dying", "over")

ROBOT_R = 0.22
SPEED = 2.0  # cells a second
TURN = 3.6  # radians a second at full turn
HP_MAX = 100
CHARGE_MAX = 8
REGEN_TO = 4  # the welder recharges by itself only this far
REGEN_TIME = 3.0
FIRE_GAP = 0.3
ARC_RANGE = 7.5
START_TIME = 1.4
EXIT_TIME = 2.4
DYING_TIME = 2.8
OVER_TIME = 2.6
STUCK_TIME = 240.0  # this long with no progress and the robot overheats
LIVES = 3

# per kind: hit points, radius, speed
STATS = {E_DRONE: (2, 0.2, 1.3), E_DRUM: (5, 0.34, 0.9), E_ARM: (3, 0.2, 0.0), E_WALKER: (9, 0.42, 0.55)}


class Thing:
    # an enemy
    def __init__(self, kind, i, j, param):
        self.kind = kind
        hp, r, sp = STATS[kind]
        self.hp = hp
        self.r = r
        self.speed = sp
        self.x = self.sx = i + 0.5
        self.z = self.sz = j + 0.5
        self.y = 0.5
        self.yaw = random.random() * 6.28
        self.vx = 0.0
        self.vz = 0.0
        self.alive = True
        self.state = 0
        self.t = 0.0  # time in this state
        self.fire_t = 1.0 + random.random()
        self.look_t = random.random() * 0.3
        self.sees = False
        self.dist = 99.0
        self.hurt = 0.0
        self.flash = 0.0
        self.roll = 0.0
        self.walk = 0.0
        self.hit_t = 0.0
        self.side = 1
        self.lastx = self.x
        self.lastz = self.z
        self.param = param
        if kind == E_DRUM:
            self.axis = param
            self.dir = 1
            self.yaw = 0.0 if param == 0 else math.pi / 2
        elif kind == E_ARM:
            dx, dz = C.DIRS[param]
            # out of the wall in direction param, into the cell
            self.x = i + 0.5 + dx * 0.5
            self.z = j + 0.5 + dz * 0.5
            self.sx = self.x - dx * 0.3
            self.sz = self.z - dz * 0.3
            self.yaw = math.atan2(-dz, -dx)
            self.state = 0
            self.cell = (i, j)


class Item:
    def __init__(self, kind, i, j, param):
        self.kind = kind
        self.x = i + 0.5
        self.z = j + 0.5
        self.param = param
        self.alive = True


class Game:
    def __init__(self, loader, count, order=None, lives=LIVES):
        # loader(n) returns level n (0-based, into the order); count: how many levels
        self.loader = loader
        self.count = count
        self.order = list(order) if order else list(range(count))
        self.events = []
        self.lives = lives
        self.stage = 0  # levels cleared so far: the score
        self.kills = 0
        self.shots_fired = 0
        self.hits = 0
        self.time = 0.0
        self.level = None
        self.level_no = -1
        self.load_stage()

    # ------------------------------------------------------------------ levels
    def load_stage(self):
        n = self.order[self.stage % len(self.order)]
        if n != self.level_no or self.level is None:
            self.level = self.loader(n)
            self.level_no = n
        self.loop = self.stage // len(self.order)
        self.harm = 1.0 + 0.3 * self.loop  # enemies hit harder every time round
        self.restart()
        self.events.append(("level", self.stage))

    def restart(self):
        # the level from the start: everything back where it was
        lv = self.level
        w, h = lv.w, lv.h
        self.w, self.h = w, h
        grid = lv.grid
        self.walk = bytearray(w * h)
        self.sight = bytearray(w * h)
        for c in range(w * h):
            k = grid[c] >> 4
            if k == C.SOLID or k == C.DOOR:
                self.walk[c] = 1
                self.sight[c] = 1
            elif k == C.LAVA:
                self.walk[c] = 1
            elif k == C.EXIT:
                self.exit_xz = ((c % w) + 0.5, (c // w) + 0.5)
        self.exit_seen = True
        self.doors = [(i, j, grid[j * w + i] & 3) for i, j in lv.doors]
        self.door_open = [0.0] * len(self.doors)
        self.door_goal = [0] * len(self.doors)
        self.things = []
        self.items = []
        for kind, i, j, param in lv.ents:
            if kind >= I_KIT:
                self.items.append(Item(kind, i, j, param))
            else:
                t = Thing(kind, i, j, param)
                if self.loop and kind in (E_DRUM, E_WALKER):
                    t.hp += 2 * self.loop
                self.things.append(t)
        self.shots = []  # [x, z, y, vx, vz, kind, life, damage]
        self.booms = []  # [x, z, y, age, size]
        sx, sz, sd = lv.start
        self.x = sx + 0.5
        self.z = sz + 0.5
        self.yaw = (0.0, math.pi / 2, math.pi, -math.pi / 2)[sd]
        self.vx = 0.0
        self.vz = 0.0
        self.kx = 0.0
        self.kz = 0.0
        self.hp = HP_MAX
        self.charge = 6
        self.keys = 0
        self.fire_t = 0.0
        self.regen_t = 0.0
        self.hurt_t = 0.0
        self.bump_t = 0.0
        self.arc_t = 0.0
        self.arc = (0.0, 0.0, 0.0, False)
        self.walked = 0.0
        self.visited = bytearray(w * h)
        self.progress_t = 0.0
        self.level_t = 0.0
        self.state = START
        self.state_t = 0.0
        self.cause = ""
        # the controls, set by the pilot
        self.move = 0.0
        self.strafe = 0.0
        self.turn = 0.0
        self.fire = False
        self.aim = 0.0

    def set_state(self, s):
        self.state = s
        self.state_t = 0.0

    # --------------------------------------------------------------- the world
    def cell(self, x, z):
        return int(z) * self.w + int(x)

    def clear(self, x0, z0, x1, z1):
        # nothing blocks sight between the two points
        return V.los(self.sight, self.w, int(x0 * 256), int(z0 * 256), int(x1 * 256), int(z1 * 256)) == 1

    def slide(self, x, z, dx, dz, r):
        # move a circle by (dx, dz) against blocked cells, one axis at a time
        walk = self.walk
        w = self.w
        nx = x + dx
        if dx:
            ci = int(nx + r) if dx > 0 else int(nx - r)
            j0 = int(z - r + 0.002)
            j1 = int(z + r - 0.002)
            for j in range(j0, j1 + 1):
                if walk[j * w + ci]:
                    nx = ci - r - 0.002 if dx > 0 else ci + 1 + r + 0.002
                    break
        nz = z + dz
        if dz:
            cj = int(nz + r) if dz > 0 else int(nz - r)
            i0 = int(nx - r + 0.002)
            i1 = int(nx + r - 0.002)
            for i in range(i0, i1 + 1):
                if walk[cj * w + i]:
                    nz = cj - r - 0.002 if dz > 0 else cj + 1 + r + 0.002
                    break
        return nx, nz

    # -------------------------------------------------------------------- step
    def step(self, dt):
        self.time += dt
        self.state_t += dt
        s = self.state
        if s == START:
            if self.state_t >= START_TIME:
                self.set_state(PLAY)
            return
        if s == OVER:
            return
        self.move_doors(dt)
        self.move_shots(dt)
        self.move_booms(dt)
        if s == PLAY:
            self.level_t += dt
            self.progress_t += dt
            self.move_robot(dt)
            self.use_tool(dt)
            self.pick_up()
            self.open_doors()
            if self.cell(self.x, self.z) == self.cell(*self.exit_xz):
                dx = self.x - self.exit_xz[0]
                dz = self.z - self.exit_xz[1]
                if dx * dx + dz * dz < 0.25:
                    self.set_state(EXITING)
                    self.events.append(("exit", self.stage))
                    return
            if self.progress_t > STUCK_TIME:
                self.die("stuck")
        self.move_things(dt)
        if s == EXITING and self.state_t >= EXIT_TIME:
            self.stage += 1
            self.load_stage()
        elif s == DYING and self.state_t >= DYING_TIME:
            self.lives -= 1
            if self.lives <= 0:
                self.set_state(OVER)
                self.events.append(("over", self.stage))
            else:
                self.restart()
                self.events.append(("retry", self.stage))

    def move_robot(self, dt):
        self.yaw += max(-1.0, min(1.0, self.turn)) * TURN * dt
        if self.yaw > math.pi:
            self.yaw -= 2 * math.pi
        elif self.yaw < -math.pi:
            self.yaw += 2 * math.pi
        fx, fz = math.cos(self.yaw), math.sin(self.yaw)
        mv = max(-1.0, min(1.0, self.move))
        st = max(-1.0, min(1.0, self.strafe))
        dx = fx * mv - fz * st
        dz = fz * mv + fx * st
        n = math.sqrt(dx * dx + dz * dz)
        if n > 1.0:
            dx /= n
            dz /= n
        k = min(1.0, dt * 9.0)
        self.vx += (dx * SPEED - self.vx) * k
        self.vz += (dz * SPEED - self.vz) * k
        px, pz = self.vx + self.kx, self.vz + self.kz
        c = self.cell(self.x, self.z)
        v = self.level.grid[c]
        if v >> 4 == C.CONV:
            ddx, ddz = C.DIRS[v & 3]
            px += ddx * 0.75
            pz += ddz * 0.75
        self.kx *= max(0.0, 1.0 - dt * 5.0)
        self.kz *= max(0.0, 1.0 - dt * 5.0)
        ox, oz = self.x, self.z
        self.x, self.z = self.slide(self.x, self.z, px * dt, pz * dt, ROBOT_R)
        self.walked += math.sqrt((self.x - ox) ** 2 + (self.z - oz) ** 2)
        c = self.cell(self.x, self.z)
        if not self.visited[c]:
            self.visited[c] = 1
            self.progress_t = 0.0
        self.fire_t -= dt
        self.hurt_t -= dt
        self.bump_t -= dt
        self.arc_t -= dt
        if self.charge < REGEN_TO:
            self.regen_t += dt
            if self.regen_t >= REGEN_TIME:
                self.regen_t = 0.0
                self.charge += 1
        else:
            self.regen_t = 0.0

    def use_tool(self, dt):
        # the arc welder: a crackling arc along the robot's aim, one charge a shot
        if not self.fire or self.fire_t > 0 or self.charge <= 0:
            return
        self.fire_t = FIRE_GAP
        self.charge -= 1
        self.shots_fired += 1
        a = self.yaw + self.aim
        ca, sa = math.cos(a), math.sin(a)
        wall = V.ray(self.sight, self.w, self.h, int(self.x * 256), int(self.z * 256), int(ca * 256),
                     int(sa * 256), int(ARC_RANGE * 256)) / 256.0
        best = None
        bd = wall
        for e in self.things:
            if not e.alive or (e.kind == E_ARM and e.state == 0):
                continue
            dx = e.sx - self.x
            dz = e.sz - self.z
            along = dx * ca + dz * sa
            if along <= 0 or along - e.r > bd:
                continue
            perp = abs(-dx * sa + dz * ca)
            if perp < e.r + 0.1:
                best = e
                bd = along - e.r * 0.5
        hx = self.x + ca * bd
        hz = self.z + sa * bd
        if best is not None:
            self.hits += 1
            best.hp -= 1
            best.hurt = 0.14
            self.progress_t = max(0.0, self.progress_t - 4.0)
            hy = best.y if best.kind == E_DRONE else 0.35
            if best.hp <= 0:
                self.kill(best)
            self.arc = (hx, hz, hy, True)
        else:
            self.arc = (hx, hz, 0.45, False)
        self.arc_t = 0.16
        self.events.append(("arc", hx, hz, self.arc[2], best is not None))

    def kill(self, e):
        e.alive = False
        self.kills += 1
        size = {E_DRONE: 0.7, E_DRUM: 1.0, E_ARM: 0.6, E_WALKER: 1.5}[e.kind]
        self.booms.append([e.sx, e.sz, max(0.0, e.y - size * 0.5) if e.kind == E_DRONE else 0.0, 0.0, size])
        self.events.append(("kill", e.kind, e.sx, e.sz))
        if e.kind == E_DRONE and random.random() < 0.3:
            it = Item(I_CELL, int(e.x), int(e.z), 0)
            it.x, it.z = e.x, e.z
            self.items.append(it)
        elif e.kind == E_WALKER:
            for k in range(2):
                it = Item(I_KIT if k == 0 else I_CELL, int(e.x), int(e.z), 0)
                it.x = e.x + (0.2 if k else -0.2)
                it.z = e.z
                self.items.append(it)

    def pick_up(self):
        for it in self.items:
            if not it.alive:
                continue
            dx = it.x - self.x
            dz = it.z - self.z
            if dx * dx + dz * dz > 0.2:
                continue
            k = it.kind
            if k == I_KIT:
                if self.hp >= HP_MAX:
                    continue
                self.hp = min(HP_MAX, self.hp + 35)
            elif k == I_CELL:
                if self.charge >= CHARGE_MAX:
                    continue
                self.charge = min(CHARGE_MAX, self.charge + 4)
            else:
                self.keys |= 1 << it.param
            it.alive = False
            self.progress_t = 0.0
            self.events.append(("pickup", k, it.param))
        if len(self.items) > 40:
            self.items = [it for it in self.items if it.alive]

    def can_open(self, k):
        c = self.doors[k][2]
        return c == 0 or (self.keys >> c) & 1

    def open_doors(self):
        for k, (i, j, c) in enumerate(self.doors):
            if self.door_goal[k]:
                continue
            dx = i + 0.5 - self.x
            dz = j + 0.5 - self.z
            if dx * dx + dz * dz < 1.3 * 1.3 and self.can_open(k):
                self.door_goal[k] = 1
                self.progress_t = 0.0
                self.events.append(("door", k))

    def move_doors(self, dt):
        for k in range(len(self.doors)):
            if self.door_goal[k] and self.door_open[k] < 1.0:
                a = min(1.0, self.door_open[k] + dt * 1.1)
                self.door_open[k] = a
                i, j, c = self.doors[k]
                ci = j * self.w + i
                if a > 0.25:
                    self.sight[ci] = 0
                if a > 0.55:
                    self.walk[ci] = 0

    # ---------------------------------------------------------------- enemies
    def move_things(self, dt):
        rx, rz = self.x, self.z
        playing = self.state == PLAY
        for e in self.things:
            if not e.alive:
                continue
            e.t += dt
            e.hurt -= dt
            e.flash -= dt
            e.fire_t -= dt
            e.hit_t -= dt
            e.look_t -= dt
            if e.look_t <= 0:
                e.look_t = 0.25
                dx = rx - e.sx
                dz = rz - e.sz
                e.dist = math.sqrt(dx * dx + dz * dz)
                e.sees = playing and e.dist < 9.0 and self.clear(e.sx, e.sz, rx, rz)
                if e.sees:
                    e.lastx, e.lastz = rx, rz
            k = e.kind
            if k == E_DRONE:
                self.drone(e, dt)
            elif k == E_DRUM:
                self.drum(e, dt)
            elif k == E_ARM:
                self.arm(e, dt)
            else:
                self.walker(e, dt)

    def shoot(self, e, speed, damage, spread, y):
        dx = self.x - e.sx
        dz = self.z - e.sz
        a = math.atan2(dz, dx) + (random.random() - 0.5) * spread
        self.shots.append([e.sx + math.cos(a) * (e.r + 0.05), e.sz + math.sin(a) * (e.r + 0.05), y,
                           math.cos(a) * speed, math.sin(a) * speed, e.kind, 3.0, damage])
        e.flash = 0.18
        self.events.append(("shoot", e.kind))

    def drone(self, e, dt):
        # hovers, closes to a few cells, circles and spits sparks
        e.y = 0.52 + 0.06 * math.sin(e.t * 3.1 + e.x)
        ax = az = 0.0
        if e.sees or e.state == 1:
            if e.sees:
                e.state = 1
            dx = e.lastx - e.x
            dz = e.lastz - e.z
            d = math.sqrt(dx * dx + dz * dz) + 1e-6
            e.yaw = math.atan2(dz, dx)
            want = 3.0
            push = (d - want) * 0.8
            if not e.sees:
                push = 1.0 if d > 0.6 else 0.0
            ax = dx / d * push - dz / d * 0.7 * e.side
            az = dz / d * push + dx / d * 0.7 * e.side
            if e.t > 1.5 + random.random() * 2:
                e.t = 0.0
                e.side = -e.side
            if e.sees and e.fire_t <= 0 and e.dist < 7.5:
                e.fire_t = 1.9 + random.random() * 1.0 - 0.2 * min(2, self.loop)
                self.shoot(e, 3.2, 7, 0.25, e.y)
        else:
            ax = math.cos(e.t * 0.7 + e.z) * 0.3
            az = math.sin(e.t * 0.6 + e.x) * 0.3
        n = math.sqrt(ax * ax + az * az)
        if n > 1:
            ax /= n
            az /= n
        k = min(1.0, dt * 3.0)
        e.vx += (ax * e.speed - e.vx) * k
        e.vz += (az * e.speed - e.vz) * k
        nx, nz = self.slide(e.x, e.z, e.vx * dt, e.vz * dt, e.r)
        if abs(nx - e.x) < abs(e.vx * dt) * 0.5 or abs(nz - e.z) < abs(e.vz * dt) * 0.5:
            e.side = -e.side
        e.x, e.z = nx, nz
        e.sx, e.sz = nx, nz

    def drum(self, e, dt):
        # rolls up and down its line; charges when the robot steps into it
        dx = self.x - e.x
        dz = self.z - e.z
        if e.axis == 0:
            along, lat = dx, dz
        else:
            along, lat = dz, dx
        speed = e.speed
        if e.state == 2:  # stunned after hitting something
            speed = 0.0
            if e.t > 0.9:
                e.state = 0
                e.t = 0.0
        elif e.sees and abs(lat) < 0.55 and abs(along) < 8:
            if e.state != 1:
                e.state = 1
                e.t = 0.0
                self.events.append(("charge", e.kind))
            e.dir = 1 if along > 0 else -1
        if e.state == 1:
            speed = min(3.3, 0.9 + e.t * 3.0)
            if not e.sees and e.t > 2.5:
                e.state = 0
        mx = speed * e.dir * dt if e.axis == 0 else 0.0
        mz = speed * e.dir * dt if e.axis == 1 else 0.0
        nx, nz = self.slide(e.x, e.z, mx, mz, e.r)
        moved = abs(nx - e.x) + abs(nz - e.z)
        if speed > 0 and moved < (abs(mx) + abs(mz)) * 0.5:
            e.dir = -e.dir
            if e.state == 1:
                e.state = 2
                e.t = 0.0
                self.events.append(("thud", e.kind, e.x, e.z))
        e.x, e.z = nx, nz
        e.sx, e.sz = nx, nz
        e.roll += moved * 1.6
        e.yaw = (0.0 if e.axis == 0 else math.pi / 2) + (0.0 if e.dir > 0 else math.pi)
        # crushing
        ddx = self.x - e.x
        ddz = self.z - e.z
        if self.state == PLAY and ddx * ddx + ddz * ddz < (e.r + ROBOT_R + 0.04) ** 2 and e.hit_t <= 0:
            e.hit_t = 0.8
            hurt = 20 if e.state == 1 else 10
            self.hurt(hurt, e.x, e.z, "drum")
            if e.axis == 0:
                self.kx += 3.2 * e.dir
                self.kz += 1.5 if ddz >= 0 else -1.5
            else:
                self.kz += 3.2 * e.dir
                self.kx += 1.5 if ddx >= 0 else -1.5
            if e.state == 1:
                e.state = 2
                e.t = 0.0

    def arm(self, e, dt):
        # hides in its wall until the robot comes near, then swings out and welds
        s = e.state
        if s == 0:
            if e.t > 1.5 and e.sees and e.dist < 4.2:
                e.state = 1
                e.t = 0.0
                self.events.append(("arm", e.sx, e.sz))
        elif s == 1:
            if e.t > 0.45:
                e.state = 2
                e.t = 0.0
                e.fire_t = 0.4
        elif s == 2:
            if e.sees and e.fire_t <= 0:
                e.fire_t = 1.25 - 0.15 * min(2, self.loop)
                self.shoot(e, 3.8, 9, 0.18, 0.45)
            if e.t > 4.5:
                e.state = 3
                e.t = 0.0
        elif s == 3:
            if e.t > 0.4:
                e.state = 0
                e.t = 0.0

    def walker(self, e, dt):
        # the press-walker: slow and heavy, lobs slag and stamps when close
        ax = az = 0.0
        if e.sees or e.state == 1:
            if e.sees:
                e.state = 1
            dx = e.lastx - e.x
            dz = e.lastz - e.z
            d = math.sqrt(dx * dx + dz * dz) + 1e-6
            e.yaw = math.atan2(dz, dx)
            if d > 1.0:
                ax, az = dx / d, dz / d
            if e.sees and e.fire_t <= 0 and e.dist > 1.6:
                e.fire_t = 2.2 - 0.2 * min(2, self.loop)
                self.shoot(e, 2.6, 10, 0.12, 0.7)
            if e.dist < 1.45 and e.hit_t <= 0 and self.state == PLAY:
                e.hit_t = 1.5
                e.flash = 0.3
                self.hurt(14, e.x, e.z, "walker")
                self.events.append(("stamp", e.x, e.z))
        nx, nz = self.slide(e.x, e.z, ax * e.speed * dt, az * e.speed * dt, e.r)
        e.walk += (abs(nx - e.x) + abs(nz - e.z)) * 1.5
        e.x, e.z = nx, nz
        e.sx, e.sz = nx, nz

    def move_shots(self, dt):
        keep = []
        for s in self.shots:
            s[6] -= dt
            if s[6] <= 0:
                continue
            nx = s[0] + s[3] * dt
            nz = s[1] + s[4] * dt
            c = self.cell(nx, nz)
            if c < 0 or c >= len(self.sight) or self.sight[c]:
                self.booms.append([s[0], s[1], s[2] - 0.15, 0.2, 0.3])
                continue
            s[0], s[1] = nx, nz
            if self.state == PLAY:
                dx = nx - self.x
                dz = nz - self.z
                if dx * dx + dz * dz < (ROBOT_R + 0.1) ** 2:
                    self.hurt(s[7], nx - s[3], nz - s[4], KIND_NAMES.get(s[5], "shot"))
                    continue
            keep.append(s)
        self.shots = keep

    def move_booms(self, dt):
        if self.booms:
            for b in self.booms:
                b[3] += dt
            self.booms = [b for b in self.booms if b[3] < 0.42]

    def hurt(self, damage, fx, fz, cause):
        damage = int(damage * self.harm + 0.5)
        self.hp -= damage
        self.hurt_t = 0.35
        rel = math.atan2(fz - self.z, fx - self.x) - self.yaw
        while rel > math.pi:
            rel -= 2 * math.pi
        while rel < -math.pi:
            rel += 2 * math.pi
        side = 2 if rel > 0.4 else 1 if rel < -0.4 else 3
        if abs(rel) > 2.6:
            side = 4
        self.events.append(("hurt", damage, side, cause))
        if self.hp <= 0:
            self.hp = 0
            self.die(cause)

    def die(self, cause):
        self.cause = cause
        self.set_state(DYING)
        self.events.append(("dead", cause))
