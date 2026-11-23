# everything flat drawn over the 3D view: the robot's arc welder at the bottom of the view
# and its arcs, sparks, flashes at the edge of the view when the robot is hit, the fades
# between levels, the HUD strip (health bar, charge pips, keys, spare robots, level
# progress) and, after a game, the bars of recent games. no words or numbers anywhere
import math
import random
from array import array

V = None  # vec.py
G = None  # game.py
A = None  # atlas.py
W3 = None  # view.py

SPARKS = 90
KEY_COL = ((0, 0, 0), (60, 235, 255), (255, 70, 230), (90, 255, 90))
FOCAL = None
TOOL_X = 56


def setup(vec, game, atlas, view):
    global V, G, A, W3, FOCAL
    V, G, A, W3 = vec, game, atlas, view
    FOCAL = 64 / math.tan(math.radians(view.FOV / 2))


class Art:
    def __init__(self, view):
        self.view = view
        self.sparks = array("i", [0] * (1 + 6 * SPARKS))
        self.flash_t = 0.0
        self.flash_side = 0
        self.flash_k = 0
        self.hurt_bar = 0.0
        self.arc_pts = []
        self.arc_t = 0.0
        self.arc_end = None
        self.recoil = 0.0
        self.blink = 0.0
        self.seen = 0
        self.ink_bg = V.ink(16, 18, 24)
        self.ink_edge = V.ink(150, 70, 20)
        self.ink_dark = V.ink(36, 40, 50)
        self.ink_pip = V.ink(80, 190, 255)
        self.ink_pip_dim = V.ink(26, 44, 70)
        self.ink_white = V.ink(255, 255, 255)
        self.ink_done = V.ink(255, 140, 30)
        self.ink_life = V.ink(200, 210, 225)
        self.key_inks = [(V.ink(r, g, b), V.ink(r // 4, g // 4, b // 4)) for r, g, b in KEY_COL]

    # --------------------------------------------------------------- 3D to 2D
    def project(self, x, y, z):
        ex, ey, ez, yaw = self.view.eye
        fx, fz = math.cos(yaw), math.sin(yaw)
        dx, dy, dz = x - ex, y - ey, z - ez
        zc = dx * fx + dz * fz
        if zc < 0.05:
            return None
        xc = -dx * fz + dz * fx
        return int(64 + xc / zc * FOCAL), int(W3.VIEW_H / 2 - dy / zc * FOCAL)

    def burst(self, x, y, n, colour, speed=60, life=500):
        ps = self.sparks
        cnt = ps[0]
        for _ in range(n):
            if cnt >= SPARKS:
                break
            a = random.random() * 6.283
            v = speed * (0.3 + random.random())
            b = 1 + cnt * 6
            ps[b] = x * 16
            ps[b + 1] = y * 16
            ps[b + 2] = int(math.cos(a) * v * 16)
            ps[b + 3] = int(math.sin(a) * v * 16 - 30 * 16)
            ps[b + 4] = int(life * (0.5 + random.random() * 0.7))
            ps[b + 5] = colour
            cnt += 1
        ps[0] = cnt

    # ----------------------------------------------------------------- events
    def events(self, g, first):
        for e in g.events[first:]:
            k = e[0]
            if k == "arc":
                self.arc_end = (e[1], e[2], e[3], e[4])
                self.arc_t = 0.14
                self.recoil = 0.12
                p = self.project(e[1], e[3], e[2])
                if p is not None:
                    if e[4]:
                        self.burst(p[0], p[1], 10, 0xFFE0A0)
                    else:
                        self.burst(p[0], p[1], 4, 0xFFC060, 40, 300)
            elif k == "kill":
                p = self.project(e[2], 0.4, e[3])
                if p is not None:
                    self.burst(p[0], p[1], 26, 0x40A0FF if e[1] == G.E_DRONE else 0x30A0FF, 90, 700)
                    self.burst(p[0], p[1], 14, 0xFFFFFF, 70, 400)
            elif k == "hurt":
                self.flash_t = 0.4
                side = e[2]
                self.flash_side = 3 if side == 3 else (7 if side == 4 else side)
                self.flash_k = min(230, 90 + e[1] * 6)
                self.hurt_bar = 0.3
            elif k == "pickup":
                self.blink = 0.5
            elif k == "stamp" or k == "thud":
                self.flash_t = max(self.flash_t, 0.15)
                if not self.flash_side:
                    self.flash_side = 4
                    self.flash_k = 60

    # ------------------------------------------------------------------ frame
    def frame(self, fb, g, dt, first_event):
        self.events(g, first_event)
        vh = W3.VIEW_H
        V.sparks(fb, self.sparks, int(dt * 1000), vh)
        self.draw_arc(fb, g, dt)
        if g.state in (G.PLAY, G.START, G.EXITING):
            self.draw_tool(fb, g, dt)
        # hits flash the edges of the view
        if self.flash_t > 0:
            k = int(self.flash_k * min(1.0, self.flash_t / 0.25))
            V.edge(fb, self.flash_side, 14, vh, 255, 40, 0, k)
            self.flash_t -= dt
            if self.flash_t <= 0:
                self.flash_side = 0
        elif g.state == G.PLAY and g.hp < 25:
            k = int(60 + 50 * math.sin(g.time * 6))
            V.edge(fb, 3, 8, vh, 200, 0, 0, k)
        self.transitions(fb, g)
        self.hud(fb, g, dt)

    def draw_arc(self, fb, g, dt):
        if self.arc_t <= 0 or self.arc_end is None:
            return
        self.arc_t -= dt
        x, z, y, hit = self.arc_end
        p = self.project(x, y, z)
        if p is None:
            return
        bx, by = self.tool_pos(g)
        sx, sy = bx + 26, by + 2
        tx, ty = p
        par = V.params
        for strand in range(2):
            px, py = sx + (strand * 6 - 3), sy
            n = 6
            for k in range(1, n + 1):
                f = k / n
                qx = int(sx + (tx - sx) * f + (0 if k == n else random.randint(-4, 4)))
                qy = int(sy + (ty - sy) * f + (0 if k == n else random.randint(-3, 3)))
                if strand == 0:
                    V.add_line(fb, par, px, py, qx, qy, 120, 200, 255)
                    V.add_line(fb, par, px + 1, py, qx + 1, qy, 60, 110, 200)
                else:
                    V.add_line(fb, par, px, py, qx, qy, 200, 220, 255)
                px, py = qx, qy
        V.glow(fb, tx, ty, 6 if hit else 4, 120, 160, 255, W3.VIEW_H)
        V.glow(fb, sx, sy, 5, 90, 150, 255, W3.VIEW_H)

    def tool_pos(self, g):
        b = g.walked * 7.0
        x = TOOL_X + int(math.sin(b) * 2.5)
        y = W3.VIEW_H - A.TOOL_H + 3 + int(abs(math.cos(b)) * 2.5) + (3 if self.recoil > 0 else 0)
        if g.state == G.EXITING:
            y += int(g.state_t * 30)
        return x, y

    def draw_tool(self, fb, g, dt):
        self.recoil -= dt
        x, y = self.tool_pos(g)
        firing = self.arc_t > 0
        V.sprite(fb, self.view.toolbuf, self.view.tool_w, A.TOOL_W if firing else 0, 0, A.TOOL_W, A.TOOL_H,
                 x, y, W3.VIEW_H, 256)
        if g.charge > 0 and not firing:
            k = 40 + int(30 * math.sin(g.time * 5))
            V.glow(fb, x + 20, y + 2, 2, k, k + 30, 160, W3.VIEW_H)
            V.glow(fb, x + 32, y + 2, 2, k, k + 30, 160, W3.VIEW_H)

    def transitions(self, fb, g):
        s, t = g.state, g.state_t
        n = 128 * W3.VIEW_H
        if s == G.START:
            k = int(256 * min(1.0, t / G.START_TIME))
            V.dim(fb, 0, n, k)
        elif s == G.EXITING:
            f = t / G.EXIT_TIME
            if f < 0.6:
                V.tint(fb, 0, n, 150, 255, 190, int(200 * f / 0.6))
            else:
                V.tint(fb, 0, n, 150, 255, 190, 200)
                V.dim(fb, 0, n, int(256 * max(0.0, 1.0 - (f - 0.6) / 0.4)))
        elif s == G.DYING:
            f = t / G.DYING_TIME
            V.tint(fb, 0, n, 120, 0, 0, int(min(180, 300 * f)))
            if f > 0.5:
                V.dim(fb, 0, n, int(256 * max(0.0, 1.0 - (f - 0.5) / 0.5)))
            if random.random() < 0.6:
                y = random.randrange(W3.VIEW_H)
                V.rect(fb, 0, y, 128, 1, V.ink(90, 20, 10))
        elif s == G.OVER:
            V.dim(fb, 0, n, 0)

    # -------------------------------------------------------------------- HUD
    def hud(self, fb, g, dt):
        y0 = W3.VIEW_H
        rect = V.rect
        rect(fb, 0, y0, 128, 128 - y0, self.ink_bg)
        rect(fb, 0, y0, 128, 1, self.ink_edge)
        # health: a segmented bar, green, amber or red; flashes white when hit
        hp = max(0, g.hp)
        segs = 12
        full = (hp * segs + G.HP_MAX - 1) // G.HP_MAX
        if self.hurt_bar > 0:
            self.hurt_bar -= dt
            on = self.ink_white
        elif hp > 60:
            on = V.ink(70, 230, 90)
        elif hp > 30:
            on = V.ink(250, 190, 40)
        else:
            on = V.ink(255, 50, 30) if int(g.time * 4) & 1 else V.ink(150, 20, 10)
        for k in range(segs):
            rect(fb, 3 + k * 4, y0 + 3, 3, 5, on if k < full else self.ink_dark)
        # charge: a pip a shot, the one recharging blinking
        for k in range(G.CHARGE_MAX):
            if k < g.charge:
                ink = self.ink_pip
            elif k == g.charge and g.charge < G.REGEN_TO and int(g.time * 3) & 1:
                ink = V.ink(40, 90, 140)
            else:
                ink = self.ink_pip_dim
            rect(fb, 3 + k * 6, y0 + 10, 4, 3, ink)
        # spare robots: small heads
        for k in range(max(0, g.lives - 1)):
            x = 56 + k * 7
            rect(fb, x, y0 + 10, 5, 3, self.ink_life)
            rect(fb, x + 1, y0 + 11, 1, 1, V.ink(60, 200, 255))
            rect(fb, x + 3, y0 + 11, 1, 1, V.ink(60, 200, 255))
        # level progress: a square for each level in the run, done ones lit
        n = len(g.order)
        here = g.stage % n
        for k in range(n):
            x = 56 + k * 6
            if k < here:
                ink = self.ink_done
            elif k == here:
                ink = self.ink_white if int(g.time * 2) & 1 else self.ink_done
            else:
                ink = self.ink_dark
            rect(fb, x, y0 + 3, 4, 4, ink)
        # times round the whole foundry: a dot each
        for k in range(min(6, g.loop)):
            rect(fb, 56 + n * 6 + 1 + k * 3, y0 + 4, 2, 2, V.ink(255, 210, 120))
        # keys: a cog for each colour this level has, filled once held
        have = 0
        for it in g.items:
            if it.kind == G.I_KEY:
                have |= 1 << it.param
        have |= g.keys
        x = 125
        for c in (3, 2, 1):
            if not (have >> c) & 1:
                continue
            x -= 10
            held = (g.keys >> c) & 1
            bright, dimk = self.key_inks[c]
            ink = bright if held else dimk
            rect(fb, x + 2, y0 + 3, 4, 8, ink)
            rect(fb, x, y0 + 5, 8, 4, ink)
            rect(fb, x + 1, y0 + 4, 6, 6, ink)
            rect(fb, x + 3, y0 + 6, 2, 2, self.ink_bg)
            if self.blink > 0 and held:
                rect(fb, x + 3, y0 + 6, 2, 2, self.ink_white)
        self.blink -= dt

    # ------------------------------------------------------------- scoreboard
    def ladder(self, fb, history, t, length):
        # after a game: a bar for each recent game's levels cleared, the new one growing
        # in, the best marked with a bright cap, over a glowing channel of metal
        screen.pen = color.black
        screen.clear()
        rect = V.rect
        for y in range(118, 128):
            k = (y - 117) * 22
            rect(fb, 0, y, 128, 1, V.ink(k + 30, k // 3, 0))
        if not history:
            return
        shown = history[-10:]
        best = max(history)
        top = max(5, best)
        w = 128 // max(len(shown), 5)
        bw = max(3, w - 4)
        x0 = (128 - w * len(shown)) // 2
        grow = min(1.0, t / (length * 0.45))
        for i, lv in enumerate(shown):
            last = i == len(shown) - 1
            h = max(2, int(96 * (lv + 0.3) / (top + 0.3) * (grow if last else 1.0)))
            x = x0 + i * w + (w - bw) // 2
            y = 114 - h
            body = V.ink(255, 140, 30) if last else V.ink(150, 80, 30)
            rect(fb, x, y, bw, h, body)
            rect(fb, x, y, 1, h, V.ink(255, 200, 120) if last else V.ink(190, 110, 50))
            for yy in range(y + 3, 114, 4):
                rect(fb, x, yy, bw, 1, V.ink(90, 40, 10))
            if lv == best and (not last or grow >= 1.0):
                cap = self.ink_white if (not last or int(t * 6) & 1) else V.ink(255, 230, 160)
                rect(fb, x - 1, y - 3, bw + 2, 2, cap)
        # a tick for every five levels up the side
        for lv in range(5, top + 1, 5):
            y = 114 - int(96 * (lv + 0.3) / (top + 0.3))
            rect(fb, 0, y, 3, 1, V.ink(200, 200, 200))
