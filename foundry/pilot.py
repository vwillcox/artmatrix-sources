# the robot's pilot: plays the game like a person would. it only knows the parts of the
# level it has seen; it plans routes over them (explore the nearest unknown edge, fetch
# keys, open their doors, make for the exit), and fights by turning to face threats,
# strafing, dodging, backing off to cover to recharge, and picking up repairs and
# charge. lower skills react late, aim loosely, waste charge and sometimes get lost
import math
import random
from array import array

G = None  # game.py
V = None  # vec.py
C = None  # cells.py
L = None  # level.py

# react: seconds before a new threat is noticed; aim: how far off the aim wanders
# (radians); tol: how close the aim must be before firing; turn: turning speed;
# strafe: chance of strafing in a fight; dodge: chance of side-stepping a shot;
# cover: health at which it backs off; kit: health at which it goes for a repair;
# waste: wild shots a second; lost: chance of losing its way now and then;
# drift: how much it wanders off its route; pause: chance of stopping to look around
SKILLS = {
    "beginner": dict(react=0.75, aim=0.13, tol=0.17, turn=0.55, strafe=0.15, dodge=0.1, cover=12, kit=30,
                     waste=0.5, lost=0.6, drift=0.35, pause=0.35, lookahead=0),
    "average": dict(react=0.45, aim=0.07, tol=0.11, turn=0.75, strafe=0.45, dodge=0.35, cover=25, kit=45,
                    waste=0.15, lost=0.3, drift=0.15, pause=0.15, lookahead=1),
    "skilled": dict(react=0.28, aim=0.04, tol=0.07, turn=0.9, strafe=0.75, dodge=0.65, cover=35, kit=55,
                    waste=0.03, lost=0.08, drift=0.05, pause=0.05, lookahead=1),
    "expert": dict(react=0.16, aim=0.02, tol=0.05, turn=1.0, strafe=0.95, dodge=0.9, cover=40, kit=62,
                   waste=0.0, lost=0.0, drift=0.0, pause=0.0, lookahead=1),
}
WAIT, ROUTE = range(2)


def setup(game, vec, cells, level):
    global G, V, C, L
    G, V, C, L = game, vec, cells, level


def wrap(a):
    while a > math.pi:
        a -= 2 * math.pi
    while a < -math.pi:
        a += 2 * math.pi
    return a


class Pilot:
    def __init__(self, skill):
        self.skill = skill if skill in SKILLS else "average"
        self.s = SKILLS[self.skill]
        self.lv = None
        self.cam = array("i", [0] * 8)
        self.cam[6] = int(math.tan(math.radians(38)) * 256)
        self.cam[7] = 200
        self.out = array("H", [0] * 600)
        self.front = array("H", [0] * 160)
        self.stats = {"lost": 0, "covers": 0, "dodges": 0, "unstick": 0, "wild": 0}

    # ----------------------------------------------------------------- knowledge
    def new_level(self, g):
        lv = g.level
        self.lv = lv
        n = lv.w * lv.h
        self.known = bytearray(n)
        self.mask = bytearray(n)
        self.dist = array("H", [0] * n)
        self.queue = array("H", [0] * n)
        self.mark = bytearray(lv.nopen)
        self.stamp = 1
        self.door_at = {j * lv.w + i: k for k, (i, j) in enumerate(lv.doors)}
        self.exit_cell = g.cell(*g.exit_xz)
        self.keys = -1
        self.reset(g)

    def reset(self, g):
        # a fresh start on the level (it keeps what it has seen)
        self.path = []
        self.goal = -1
        self.goal_kind = ""
        self.plan_t = 0.0
        self.look_t = 0.0
        self.noticed = {}
        self.target = None
        self.strafe_dir = 1
        self.strafe_t = 0.0
        self.aim_err = 0.0
        self.aim_t = 0.0
        self.mode = ROUTE
        self.mode_t = 0.0
        self.lost_t = 0.0
        self.next_lost = 25 + random.random() * 30
        self.cover_t = 0.0
        self.retreat = None
        self.trail = []
        self.stuck_t = 0.0
        self.unstick_t = 0.0
        self.last_pos = (g.x, g.z)
        self.dodge_t = 0.0
        self.dodge_dir = 0
        self.judged = set()
        self.wild_t = 0.0
        self.pause_t = 0.0
        self.spin = 0.0
        self.level_t = g.level_t

    def learn(self, g, c):
        if self.known[c]:
            return
        self.known[c] = 1
        self.mask[c] = self.passable(g, c)

    def passable(self, g, c):
        v = g.level.grid[c]
        k = v >> 4
        if k == C.FLOOR or k == C.CONV or k == C.EXIT:
            return 1
        if k == C.DOOR:
            d = self.door_at[c]
            return 1 if (g.door_goal[d] or g.can_open(d)) else 0
        return 0

    def look(self, g):
        # what the robot can see from here: cells in its view wedge with a clear line
        lv = g.level
        cam = self.cam
        cam[0] = int(g.x * 256)
        cam[1] = int(g.z * 256)
        fx, fz = math.cos(g.yaw), math.sin(g.yaw)
        cam[2] = int(fx * 256)
        cam[3] = int(fz * 256)
        cam[4] = int(-fz * 256)
        cam[5] = int(fx * 256)
        ci, cj = int(g.x), int(g.z)
        self.stamp = (self.stamp % 250) + 1
        n = V.visible(L.SPIRAL, len(L.SPIRAL) // 2, lv.oidx, lv.bits, lv.block_of(ci, cj), lv.w, lv.h, ci, cj,
                      cam, self.out, self.mark, self.stamp)
        w = lv.w
        x256, z256 = cam[0], cam[1]
        sight = g.sight
        for k in range(min(n, 70)):
            c = lv.opens[self.out[k]]
            if self.known[c]:
                continue
            if V.los(sight, w, x256, z256, (c % w) * 256 + 128, (c // w) * 256 + 128):
                self.learn(g, c)
        c = ci + cj * w
        for dc in (0, 1, -1, w, -w, w + 1, w - 1, -w + 1, -w - 1):
            if 0 <= c + dc < len(self.known):
                self.learn(g, c + dc)

    # ------------------------------------------------------------------ planning
    def plan(self, g):
        lv = g.level
        w = lv.w
        if g.keys != self.keys:
            self.keys = g.keys
            for c, d in self.door_at.items():
                if self.known[c]:
                    self.mask[c] = 1 if (g.door_goal[d] or g.can_open(d)) else 0
        start = g.cell(g.x, g.z)
        self.mask[start] = 1
        V.bfs(self.mask, w, lv.h, start, self.dist, self.queue)
        dist = self.dist
        s = self.s
        goal, kind = -1, ""
        # wanted things it knows about, by how far away they are
        best_key = None
        best_kit = None
        best_cell = None
        for it in g.items:
            if not it.alive:
                continue
            c = g.cell(it.x, it.z)
            if not self.known[c] or dist[c] == 0xFFFF:
                continue
            d = dist[c]
            if it.kind == G.I_KEY:
                if not (g.keys >> it.param) & 1 and (best_key is None or d < best_key[0]):
                    best_key = (d, c)
            elif it.kind == G.I_KIT:
                if best_kit is None or d < best_kit[0]:
                    best_kit = (d, c)
            elif best_cell is None or d < best_cell[0]:
                best_cell = (d, c)
        if self.lost_t > 0 and self.goal_kind == "lost" and self.goal >= 0 and dist[self.goal] != 0xFFFF:
            goal, kind = self.goal, "lost"
        elif best_kit and g.hp < s["kit"] and best_kit[0] < 16:
            goal, kind = best_kit[1], "kit"
        elif best_cell and g.charge <= 2 and best_cell[0] < 14:
            goal, kind = best_cell[1], "charge"
        elif self.known[self.exit_cell] and dist[self.exit_cell] != 0xFFFF:
            goal, kind = self.exit_cell, "exit"
            # a careful pilot tops up on the way if it's nearly passing
            if best_kit and g.hp < 80 and best_kit[0] < 5 and s["kit"] > 50:
                goal, kind = best_kit[1], "kit"
        elif best_key:
            goal, kind = best_key[1], "key"
        else:
            n = V.frontier(dist, self.known, lv.grid, w, lv.h, self.front, len(self.front))
            if n:
                cands = sorted((dist[self.front[k]], self.front[k]) for k in range(n))
                if self.lost_t > 0 or random.random() < s["drift"]:
                    goal = random.choice(cands)[1]
                else:
                    # the nearest, but not where it is standing unless nothing else
                    goal = cands[0][1]
                    if goal == start and len(cands) > 1 and cands[1][0] < 4:
                        goal = cands[1][1]
                kind = "explore"
            elif best_cell and g.charge < G.CHARGE_MAX:
                goal, kind = best_cell[1], "charge"
            elif best_kit and g.hp < G.HP_MAX:
                goal, kind = best_kit[1], "kit"
        if goal < 0:
            goal, kind = self.wander(g, dist)
        self.goal, self.goal_kind = goal, kind
        self.path = self.route(goal, start, w)

    def wander(self, g, dist):
        # somewhere it has been, at random
        lv = g.level
        for _ in range(30):
            c = lv.opens[random.randrange(lv.nopen)]
            if dist[c] != 0xFFFF and dist[c] > 2:
                return c, "wander"
        return g.cell(g.x, g.z), "wander"

    def route(self, goal, start, w):
        # back from the goal down the distances: the cells to walk through, in order
        dist = self.dist
        if goal < 0 or dist[goal] == 0xFFFF:
            return []
        out = [goal]
        c = goal
        n = len(dist)
        guard = 0
        while c != start and guard < 400:
            guard += 1
            d = dist[c]
            for dc in (1, -1, w, -w):
                m = c + dc
                if 0 <= m < n and dist[m] == d - 1 and not (dc == 1 and m % w == 0) and \
                        not (dc == -1 and c % w == 0):
                    c = m
                    break
            else:
                break
            out.append(c)
        out.reverse()
        if len(out) > 1 and out[0] == start:
            out.pop(0)
        return out

    # --------------------------------------------------------------------- play
    def update(self, g, dt):
        g.move = g.strafe = g.turn = 0.0
        g.fire = False
        g.aim = 0.0
        if g.level is not self.lv:
            self.new_level(g)
        if g.level_t < self.level_t:
            self.reset(g)
        self.level_t = g.level_t
        if g.state != G.PLAY:
            return
        s = self.s
        self.look_t -= dt
        if self.look_t <= 0:
            self.look_t = 0.2
            self.look(g)
        self.mode_t += dt
        self.lost_t -= dt
        self.next_lost -= dt
        if self.next_lost <= 0:
            self.next_lost = 25 + random.random() * 35
            if random.random() < s["lost"]:
                # it loses its way for a while: wanders off somewhere it has been
                self.lost_t = 5 + random.random() * 10
                self.stats["lost"] += 1
                self.lose_way(g)
        self.plan_t -= dt
        here = g.cell(g.x, g.z)
        if not self.trail or self.trail[-1] != here:
            self.trail.append(here)
            if len(self.trail) > 24:
                del self.trail[0]
        if self.plan_t <= 0 or not self.path:
            self.plan_t = 0.5
            self.plan(g)
        threat = self.threat(g, dt)
        self.drive(g, dt, threat)
        self.unstick(g, dt)

    def lose_way(self, g):
        V.bfs(self.mask, g.level.w, g.level.h, g.cell(g.x, g.z), self.dist, self.queue)
        c, k = self.wander(g, self.dist)
        self.goal = c
        self.goal_kind = "lost"
        self.path = self.route(c, g.cell(g.x, g.z), g.level.w)

    def threat(self, g, dt):
        # the enemy to deal with now, if any (after the time it takes to notice one)
        s = self.s
        best = None
        bscore = 1e9
        now = g.level_t
        for e in g.things:
            if not e.alive or not e.sees:
                continue
            if e.kind == G.E_ARM and e.state == 0:
                continue
            k = id(e)
            if k not in self.noticed:
                self.noticed[k] = now + s["react"] * (0.6 + 0.8 * random.random())
            if now < self.noticed[k]:
                continue
            score = e.dist
            if e.kind == G.E_DRUM and e.state == 1:
                score -= 3
            if e.kind == G.E_WALKER:
                score -= 1
            if score < bscore:
                bscore = score
                best = e
        if best is None and self.target is not None and self.target.alive and self.target.sees is False:
            # keep facing where it was for a moment
            self.lose_t = getattr(self, "lose_t", 0.0) + dt
            if self.lose_t < 1.0:
                return self.target
        self.lose_t = 0.0
        self.target = best
        if len(self.noticed) > 40:
            self.noticed = {}
        return best

    def drive(self, g, dt, e):
        s = self.s
        x, z = g.x, g.z
        # where the route goes next
        px = pz = 0.0
        if self.path:
            c = self.path[0]
            w = g.level.w
            tx, tz = c % w + 0.5, c // w + 0.5
            if (tx - x) ** 2 + (tz - z) ** 2 < 0.12 or g.cell(x, z) == c and len(self.path) > 1 and \
                    (tx - x) ** 2 + (tz - z) ** 2 < 0.3:
                self.path.pop(0)
                if self.path:
                    c = self.path[0]
                    tx, tz = c % w + 0.5, c // w + 0.5
            if s["lookahead"] and len(self.path) > 1:
                c2 = self.path[1]
                ax, az = c2 % w + 0.5, c2 // w + 0.5
                if abs(ax - tx) + abs(az - tz) < 1.1 and g.clear(x, z, ax, az) and self.walkable(g, x, z, ax, az):
                    tx, tz = ax, az
            px, pz = tx - x, tz - z
            n = math.sqrt(px * px + pz * pz)
            if n > 1e-6:
                px /= n
                pz /= n
        self.pause_t -= dt
        if e is None:
            self.target = None
            if self.pause_t > 0:
                # stopped to look around
                g.turn = self.spin
                return
            if self.path and s["pause"] and random.random() < s["pause"] * dt * 0.08:
                self.pause_t = 0.8 + random.random() * 1.4
                self.spin = random.choice((-0.6, 0.6))
            self.dodge(g, dt, s)
            if px or pz:
                want = math.atan2(pz, px)
                err = wrap(want - g.yaw)
                g.turn = max(-1.0, min(1.0, err * 3.0)) * s["turn"]
                ahead = math.cos(err)
                g.move = ahead if abs(err) < 1.1 else 0.0
                if self.lost_t > 0:
                    g.move *= 0.6
            if s["waste"] and random.random() < s["waste"] * dt * 0.15 and g.charge > 1:
                # a nervous shot at nothing
                g.fire = True
                g.aim = (random.random() - 0.5) * 0.4
                self.stats["wild"] += 1
            # charge back up while there's nothing about
            return
        # a fight: face it, aim, shoot, and move around it
        dx, dz = e.sx - x, e.sz - z
        d = math.sqrt(dx * dx + dz * dz) + 1e-6
        self.aim_t -= dt
        if self.aim_t <= 0:
            self.aim_t = 0.25 + random.random() * 0.35
            # a rough bell curve (MicroPython has no random.gauss), spread about s["aim"]
            self.aim_err = (random.random() + random.random() + random.random() - 1.5) * s["aim"] * 2.0
        want = math.atan2(dz, dx) + self.aim_err
        err = wrap(want - g.yaw)
        g.turn = max(-1.0, min(1.0, err * 4.0)) * s["turn"]
        size = math.atan2(e.r, d)
        if d < G.ARC_RANGE and g.charge > 0 and e.sees:
            if abs(err) < s["tol"] + size * 0.5:
                g.fire = True
            elif random.random() < s["waste"] * dt * 2 and abs(err) < 3 * s["tol"]:
                g.fire = True
                self.stats["wild"] += 1
        fx, fz = math.cos(g.yaw), math.sin(g.yaw)
        # backing off to cover: low on health or out of charge
        if (g.hp < s["cover"] or g.charge == 0) and self.retreat is None and len(self.trail) > 2:
            self.retreat = 2.5 + random.random() * 2
            self.stats["covers"] += 1
        if self.retreat is not None:
            self.retreat -= dt
            if self.retreat <= 0 or (g.charge >= 3 and g.hp >= s["cover"]):
                self.retreat = None
            else:
                back = self.back_step(g)
                if back is not None:
                    bx, bz = back
                    g.move = bx * fx + bz * fz
                    g.strafe = -bx * fz + bz * fx
                    g.fire = g.fire and g.charge > 0
                    return
        # keep a sensible distance
        k = e.kind
        if k == G.E_DRONE:
            near, far = 1.8, 4.5
        elif k == G.E_WALKER:
            near, far = 2.8, 6.0
        elif k == G.E_DRUM:
            near, far = 2.5, 7.0
        else:
            near, far = 2.2, 5.5
        mv = 0.0
        if d < near:
            mv = -0.8
        elif d > far:
            mv = 0.7
        # carry on along the route while facing the enemy (if it's not right ahead)
        if (px or pz) and d > near:
            mv += 0.5 * (px * fx + pz * fz)
            st_route = 0.5 * (-px * fz + pz * fx)
        else:
            st_route = 0.0
        self.strafe_t -= dt
        if self.strafe_t <= 0:
            self.strafe_t = 0.6 + random.random() * 0.9
            self.strafe_dir = random.choice((-1, 1)) if random.random() < s["strafe"] else 0
        st = self.strafe_dir * 0.8 + st_route
        # a drum rolling down its line at the robot: get out of the line
        if k == G.E_DRUM and e.state == 1:
            if e.axis == 0:
                lx, lz = 0.0, (1.0 if z >= e.z else -1.0)
            else:
                lx, lz = (1.0 if x >= e.x else -1.0), 0.0
            if random.random() < s["dodge"] * 3 * dt or self.dodge_dir:
                side = self.side_open(g, lx, lz)
                if side is not None:
                    lx, lz = side
                    st = -lx * fz + lz * fx
                    mv = lx * fx + lz * fz
                    self.dodge_dir = 1
            g.move = mv
            g.strafe = st
            return
        self.dodge_dir = 0
        g.move = max(-1.0, min(1.0, mv))
        g.strafe = max(-1.0, min(1.0, st))
        self.dodge(g, dt, s)

    def dodge(self, g, dt, s):
        # side-step a shot coming straight at the robot
        self.dodge_t -= dt
        if self.dodge_t > 0:
            g.strafe = self.dodge_side
            return
        for sh in g.shots:
            k = id(sh)
            if k in self.judged:
                continue
            rx, rz = g.x - sh[0], g.z - sh[1]
            vx, vz = sh[3], sh[4]
            vv = vx * vx + vz * vz
            t = (rx * vx + rz * vz) / vv if vv else 0
            if t <= 0 or t > 0.9:
                continue
            self.judged.add(k)
            cx, cz = sh[0] + vx * t - g.x, sh[1] + vz * t - g.z
            if cx * cx + cz * cz > 0.3 * 0.3:
                continue
            if random.random() < s["dodge"]:
                fx, fz = math.cos(g.yaw), math.sin(g.yaw)
                # step away from the line the shot travels
                side = -vx * fz + vz * fx
                self.dodge_side = 1.0 if side < 0 else -1.0
                if random.random() < 0.3:
                    self.dodge_side = -self.dodge_side
                self.dodge_t = 0.35
                self.stats["dodges"] += 1
                g.strafe = self.dodge_side
                break
        if len(self.judged) > 60:
            self.judged = set()

    def side_open(self, g, lx, lz):
        # a free cell beside the robot, off a drum's line (try the given side first)
        c = g.cell(g.x, g.z)
        w = g.level.w
        for sx, sz in ((lx, lz), (-lx, -lz)):
            m = c + int(sx) + int(sz) * w
            if 0 <= m < len(g.walk) and not g.walk[m]:
                return sx, sz
        return None

    def back_step(self, g):
        # the way back along the trail it came by
        w = g.level.w
        here = g.cell(g.x, g.z)
        for c in reversed(self.trail[:-1]):
            if c != here:
                tx, tz = c % w + 0.5, c // w + 0.5
                dx, dz = tx - g.x, tz - g.z
                n = math.sqrt(dx * dx + dz * dz)
                if n < 1e-6:
                    return None
                if n > 1.6:
                    return None
                return dx / n, dz / n
        return None

    def walkable(self, g, x0, z0, x1, z1):
        return V.los(g.walk, g.level.w, int(x0 * 256), int(z0 * 256), int(x1 * 256), int(z1 * 256)) == 1

    def unstick(self, g, dt):
        # pushing against something for a while: back off sideways and think again
        if self.unstick_t > 0:
            self.unstick_t -= dt
            g.move = -0.6
            g.strafe = self.strafe_dir or 1
            return
        lx, lz = self.last_pos
        moved = abs(g.x - lx) + abs(g.z - lz)
        if (abs(g.move) > 0.3 or abs(g.strafe) > 0.3) and moved < 0.4 * dt:
            self.stuck_t += dt
        else:
            self.stuck_t = max(0.0, self.stuck_t - dt * 0.5)
        self.last_pos = (g.x, g.z)
        if self.stuck_t > 1.5:
            self.stuck_t = 0.0
            self.unstick_t = 0.5
            self.strafe_dir = random.choice((-1, 1))
            self.plan_t = 0.0
            self.path = []
            self.stats["unstick"] += 1
