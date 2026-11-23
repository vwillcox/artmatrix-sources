# the 3D view, drawn by pico3d (the firmware's C renderer): every open cell of the level is
# a small mesh (floor, walls, channel lips) with the light baked into its corners, in one
# textured material; each frame only the cells in the camera block's visible set that
# fall inside the view wedge are drawn, nearest first. doors are slabs that rise; things
# are cut-out sprite cards facing the camera
import math
from array import array

import pico3d

V3 = pico3d.vec3
M4 = pico3d.mat4
V = None  # vec.py
C = None  # cells.py
A = None  # atlas.py
L = None  # level.py
G = None  # game.py

VIEW_H = 112  # rows of 3D view; the HUD strip is below
FOV = 72.0
NEAR = 0.06
FAR = 11.0
FOG_NEAR = 3.0
FOG_FAR = 10.0
SHIFT = (64 - VIEW_H / 2) / 64  # moves the horizon up to the middle of the view
POOL = 18  # sprite cards a frame
DOOR_TINT = ((255, 255, 255), (90, 250, 255), (255, 90, 240), (110, 255, 110))
KEY_TINT = ((255, 255, 255), (60, 240, 255), (255, 70, 230), (90, 255, 90))
SHOT_TINT = {1: (120, 190, 255), 3: (255, 170, 60), 4: (255, 90, 40)}
SECTOR = math.pi / 4


def setup(vec, cells, atlas, level, game):
    global V, C, A, L, G
    V, C, A, L, G = vec, cells, atlas, level, game


def engine_cores():
    # rasterise on both cores: the screen is split into bands, one a core
    try:
        pico3d.engine.cores(2)
    except Exception:
        pass


def load_ftx(path):
    # a palettised picture from a tools/ file: (width, height, RGBA bytearray)
    import struct
    with open(path, "rb") as f:
        head = f.read(12)
        magic, w, h, n = struct.unpack("<4sHHH", head[:10])
        pal = bytearray(n * 4)
        f.readinto(pal)
        idx = bytearray(w * h)
        f.readinto(idx)
    out = bytearray(w * h * 4)
    V.expand(out, idx, pal, w * h)
    return w, h, out


class Card:
    # one sprite card: a unit quad standing on its bottom edge, with its own texture
    # corners and colours so it can show any cell of the sheet
    def __init__(self):
        self.pos = array("f", [-0.5, 0, 0, 0.5, 0, 0, 0.5, 1, 0, -0.5, 1, 0])
        self.uvs = array("f", [0.0] * 8)
        self.cols = array("I", [0xFFFFFF] * 4)
        self.idx = array("H", [0, 1, 2, 0, 2, 3])
        self.mesh = pico3d.mesh(self.pos, self.idx, uvs=self.uvs, colors=self.cols)
        self.cell = -1
        self.flip = 0
        self.col = 0xFFFFFF

    def show(self, cell, flip):
        if cell == self.cell and flip == self.flip:
            return
        self.cell = cell
        self.flip = flip
        x = (cell % A.COLS) * A.CELL
        y = (cell // A.COLS) * A.CELL
        u0 = (x + 0.5) / A.SHEET_W
        u1 = (x + A.CELL - 0.5) / A.SHEET_W
        v0 = (y + 0.5) / A.SHEET_H
        v1 = (y + A.CELL - 0.5) / A.SHEET_H
        if flip:
            u0, u1 = u1, u0
        uv = self.uvs
        uv[0] = u0
        uv[1] = v1
        uv[2] = u1
        uv[3] = v1
        uv[4] = u1
        uv[5] = v0
        uv[6] = u0
        uv[7] = v0

    def colour(self, c):
        if c != self.col:
            self.col = c
            cs = self.cols
            cs[0] = c
            cs[1] = c
            cs[2] = c
            cs[3] = c


class Door:
    def __init__(self, axis, i, j, light):
        self.axis, self.i, self.j = axis, i, j
        self.pos = array("f", [0.0] * 36)
        self.uvs = array("f", [0.0] * 24)
        self.cols = array("I", [light] * 12)
        self.idx = array("H", [0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7, 8, 9, 10, 8, 10, 11])
        self.bottom = -1.0
        self.place(0.0)
        self.mesh = pico3d.mesh(self.pos, self.idx, uvs=self.uvs, colors=self.cols)

    def place(self, bottom):
        # move the slab up to `bottom`; the texture rises with it
        if bottom == self.bottom:
            return
        self.bottom = bottom
        fs = C.door_faces(self.axis, self.i, self.j, bottom)
        p = self.pos
        k = 0
        for f in fs:
            for v in f:
                p[k] = v
                k += 1
        u0, v0, u1, v1 = C.tile_uv(C.T_DOOR)
        vt = v1 - (v1 - v0) * (C.WALL_H - bottom) / C.WALL_H
        uv = self.uvs
        for f in range(2):
            b = f * 8
            uv[b] = u0
            uv[b + 1] = v1
            uv[b + 2] = u1
            uv[b + 3] = v1
            uv[b + 4] = u1
            uv[b + 5] = vt
            uv[b + 6] = u0
            uv[b + 7] = vt
        d0, e0, d1, e1 = C.tile_uv(C.T_DARK)
        for k, (a, b) in enumerate(((d0, e1), (d1, e1), (d1, e0), (d0, e0))):
            uv[16 + k * 2] = a
            uv[17 + k * 2] = b
        if hasattr(self, "mesh"):
            self.mesh.update_bounds()


class View:
    def __init__(self, folder, glow):
        self.glow = glow
        w, h, buf = load_ftx(folder + "/data/tex.bin")
        self.texbuf = buf
        self.tex = image(w, h, buf)
        w, h, buf = load_ftx(folder + "/data/spr.bin")
        self.sprbuf = buf
        self.spr = image(w, h, buf)
        w, h, buf = load_ftx(folder + "/data/tool.bin")
        self.toolbuf = buf
        self.tool_w = w
        self.lava_src = bytearray(4096)
        self.conv_src = bytearray(4096)
        V.grab(self.texbuf, self.lava_src, C.T_LAVA)
        V.grab(self.texbuf, self.conv_src, C.T_CONV)
        self.wall_mat = pico3d.material(texture=self.tex, shading=pico3d.material.UNLIT, alpha_cutoff=0)
        self.spr_mat = pico3d.material(texture=self.spr, shading=pico3d.material.UNLIT, alpha_cutoff=128)
        self.ident = M4()
        self.proj = M4().translate(0, SHIFT, 0) * M4.perspective(FOV, 1.0, NEAR, FAR)
        self.up = V3(0, 1, 0)
        self.surfs = {}
        self.cards = [Card() for _ in range(POOL)]
        self.cam = array("i", [0] * 8)
        self.cam[6] = int(math.tan(math.radians(FOV / 2)) * 256) + 8
        self.cam[7] = int(0.9 * 256)
        self.out = array("H", [0] * 600)
        self.level = None
        self.meshes = None
        self.doors = []
        self.mark = None
        self.stamp = 1
        self.vp = None
        self.drawn = 0
        self.view_rect = rect(0, 0, 128, VIEW_H)
        self.full_rect = rect(0, 0, 128, 128)
        self.t = 0.0
        self.eye = (0.0, 0.0, 0.0, 0.0)

    # ------------------------------------------------------------- level meshes
    def begin(self, level):
        # start building a level's meshes; build() then does a slice of it a call
        self.level = level
        self.meshes = None
        self.cols = level.colours(self.glow)
        nf = len(level.light) // 4
        self.pos = array("f", [0.0] * (nf * 12))
        self.uvs = array("f", [0.0] * (nf * 8))
        self.vcol = array("I", [0] * (nf * 4))
        self.idx = array("H", [0] * (nf * 6))
        self.new_meshes = [None] * level.nopen
        self.k = 0
        self.f = 0
        self.mark = bytearray(level.nopen)
        self.doors = []

    def build(self, n=40):
        # makes the meshes of the next n cells; True when the level is ready
        lv = self.level
        grid, w, h = lv.grid, lv.w, lv.h
        pos, uvs, vcol, idx, light, cols = self.pos, self.uvs, self.vcol, self.idx, lv.light, self.cols
        end = min(lv.nopen, self.k + n)
        f = self.f
        for k in range(self.k, end):
            c = lv.opens[k]
            i = c % w
            j = c // w
            f0 = f
            for tile, rot, cs in C.faces(grid, w, h, i, j):
                b = f * 12
                for q in range(12):
                    pos[b + q] = cs[q]
                u0, v0, u1, v1 = C.tile_uv(tile)
                b = f * 8
                for q in range(4):
                    r = (q + rot) & 3
                    uvs[b + q * 2] = u1 if (r == 1 or r == 2) else u0
                    uvs[b + q * 2 + 1] = v0 if r >= 2 else v1
                b = f * 4
                for q in range(4):
                    vcol[b + q] = cols[light[b + q]]
                b = f * 6
                v = (f - f0) * 4
                idx[b] = v
                idx[b + 1] = v + 1
                idx[b + 2] = v + 2
                idx[b + 3] = v
                idx[b + 4] = v + 2
                idx[b + 5] = v + 3
                f += 1
            self.new_meshes[k] = pico3d.mesh(memoryview(pos)[f0 * 12:f * 12], memoryview(idx)[f0 * 6:f * 6],
                                             uvs=memoryview(uvs)[f0 * 8:f * 8], colors=memoryview(vcol)[f0 * 4:f * 4])
        self.f = f
        self.k = end
        if end < lv.nopen:
            return False
        for n, (i, j) in enumerate(lv.doors):
            v = grid[j * w + i]
            light = self.cols[lv.cell_light[lv.oidx[j * w + i]]]
            tr, tg, tb = DOOR_TINT[v & 3]
            light = (((light & 255) * tr) >> 8) | (((((light >> 8) & 255) * tg) >> 8) << 8) | \
                ((((light >> 16) & 255) * tb >> 8) << 16)
            d = Door(C.door_axis(grid, w, h, i, j), i, j, light)
            d.o = lv.oidx[j * w + i]
            self.doors.append(d)
        self.meshes = self.new_meshes
        self.new_meshes = None
        return True

    # ------------------------------------------------------------------ drawing
    def surface(self):
        s = self.surfs.get(id(screen))
        if s is None:
            s = pico3d.surface(screen)
            s.fog = color.black
            s.fog_near = FOG_NEAR
            s.fog_far = FOG_FAR
            self.surfs[id(screen)] = s
        return s

    def animate(self, dt):
        self.t += dt
        t = self.t
        V.scroll(self.texbuf, self.lava_src, C.T_LAVA, int(t * 3.0) & 31, int(t * 5.0) & 31)
        V.scroll(self.texbuf, self.conv_src, C.T_CONV, 0, int(t * 12.0) & 31)

    def draw(self, g, ex, ey, ez, yaw, pitch):
        # the 3D view from (ex, ey, ez) looking along yaw (radians, 0 = east, pi/2 =
        # south), tipped by pitch (how far the gaze drops in a unit)
        lv = self.level
        surf = self.surface()
        screen.clip = self.view_rect
        screen.pen = color.black
        screen.clear()
        surf.clear_depth()
        fx = math.cos(yaw)
        fz = math.sin(yaw)
        self.eye = (ex, ey, ez, yaw)
        vp = self.proj * M4.look_at(V3(ex, ey, ez), V3(ex + fx, ey - pitch, ez + fz), self.up)
        self.vp = vp
        cam = self.cam
        cam[0] = int(ex * 256)
        cam[1] = int(ez * 256)
        cam[2] = int(fx * 256)
        cam[3] = int(fz * 256)
        cam[4] = int(-fz * 256)
        cam[5] = int(fx * 256)
        ci = int(g.x)
        cj = int(g.z)
        st = self.stamp = (self.stamp % 250) + 1
        n = V.visible(L.SPIRAL, len(L.SPIRAL) // 2, lv.oidx, lv.bits, lv.block_of(ci, cj), lv.w, lv.h, ci, cj,
                      cam, self.out, self.mark, st)
        mark = self.mark
        render = surf.render
        ident = self.ident
        mat = self.wall_mat
        # doors first, so whatever they hide fails the depth test cheaply
        for k, d in enumerate(self.doors):
            if mark[d.o] == st:
                amount = g.door_open[k]
                if amount < 0.99:
                    d.place(amount * (C.WALL_H - 0.02))
                    render(d.mesh, ident, vp, mat)
        meshes = self.meshes
        out = self.out
        for k in range(n):
            render(meshes[out[k]], ident, vp, mat)
        self.drawn = n
        self.things(g, surf, vp, yaw)
        screen.clip = self.full_rect

    def light_at(self, x, z):
        # the baked light where a thing stands, lifted so things read in the dark
        lv = self.level
        o = lv.oidx[int(z) * lv.w + int(x)]
        c = self.cols[lv.cell_light[o]] if o != 0xFFFF else 0x404040
        r = (c & 255) + 90
        gg = ((c >> 8) & 255) + 90
        b = ((c >> 16) & 255) + 90
        return (r if r < 255 else 255) | ((gg if gg < 255 else 255) << 8) | ((b if b < 255 else 255) << 16)

    def things(self, g, surf, vp, yaw):
        # every visible thing as a card turned to face the camera
        lv = self.level
        mark = self.mark
        st = self.stamp
        w = lv.w
        oidx = lv.oidx
        face = math.degrees(math.atan2(-math.cos(yaw), -math.sin(yaw)))
        used = 0
        cards = self.cards
        ex, ez = self.eye[0], self.eye[2]
        mat = self.spr_mat
        render = surf.render
        t = self.t
        for e in g.things:
            if used >= POOL:
                break
            o = oidx[int(e.z) * w + int(e.x)]
            if o == 0xFFFF or mark[o] != st:
                continue
            cell, size, y, col, flip = self.look(e, ex, ez, t)
            if cell < 0:
                continue
            card = cards[used]
            used += 1
            card.show(cell, flip)
            if col is None:
                col = self.light_at(e.x, e.z)
            card.colour(col)
            m = M4().translate(e.sx, y, e.sz).rotate_y(face).scale(size, size, 1)
            render(card.mesh, m, vp, mat)
        for it in g.items:
            if used >= POOL:
                break
            if not it.alive:
                continue
            o = oidx[int(it.z) * w + int(it.x)]
            if o == 0xFFFF or mark[o] != st:
                continue
            card = cards[used]
            used += 1
            k = it.kind
            if k == G.I_KEY:
                card.show(A.KEY, 0)
                tr, tg, tb = KEY_TINT[it.param]
                card.colour(tr | (tg << 8) | (tb << 16))
                size = 0.34
            else:
                card.show(A.KIT if k == G.I_KIT else A.CHARGE, 0)
                card.colour(self.light_at(it.x, it.z))
                size = 0.36
            bob = 0.04 * math.sin(t * 3.0 + it.x * 1.7)
            m = M4().translate(it.x, 0.03 + bob, it.z).rotate_y(face).scale(size, size, 1)
            render(card.mesh, m, vp, mat)
        for s in g.shots:
            if used >= POOL:
                break
            o = oidx[int(s[1]) * w + int(s[0])]
            if o == 0xFFFF or mark[o] != st:
                continue
            card = cards[used]
            used += 1
            card.show(A.BLOB, 0)
            tr, tg, tb = SHOT_TINT.get(s[5], (255, 200, 120))
            card.colour(tr | (tg << 8) | (tb << 16))
            m = M4().translate(s[0], s[2] - 0.09, s[1]).rotate_y(face).scale(0.2, 0.2, 1)
            render(card.mesh, m, vp, mat)
        for b in g.booms:
            if used >= POOL:
                break
            o = oidx[int(b[1]) * w + int(b[0])]
            if o == 0xFFFF or mark[o] != st:
                continue
            card = cards[used]
            used += 1
            f = int(b[3] / 0.14)
            card.show(A.BOOM + (f if f < 3 else 2), 0)
            card.colour(0xFFFFFF)
            m = M4().translate(b[0], b[2], b[1]).rotate_y(face).scale(b[4], b[4], 1)
            render(card.mesh, m, vp, mat)
        if g.exit_seen and used < POOL:
            x, z = g.exit_xz
            o = oidx[int(z) * w + int(x)]
            if o != 0xFFFF and mark[o] == st:
                card = cards[used]
                used += 1
                card.show(A.BEACON, 0)
                k = int(200 + 55 * math.sin(t * 4.0))
                card.colour(k | (255 << 8) | (k << 16))
                m = M4().translate(x, 0.0, z).rotate_y(face).scale(0.7, 1.0, 1)
                render(card.mesh, m, vp, mat)
        self.cards_used = used

    def look(self, e, ex, ez, t):
        # which sheet cell an enemy shows from here: (cell, size, height, colour or None
        # for the light where it stands, mirrored)
        k = e.kind
        hit = e.hurt > 0
        col = 0xFFFFFF if hit else None
        if not e.alive:
            if k == G.E_DRONE:
                return A.WRECK_DRONE, 0.42, 0.0, None, 0
            if k == G.E_DRUM:
                return A.WRECK_DRUM, 0.7, 0.0, None, 0
            if k == G.E_WALKER:
                return A.WRECK_WALKER, 1.0, 0.0, None, 0
            return -1, 0, 0, None, 0
        rel = math.atan2(ez - e.z, ex - e.x) - e.yaw
        a8 = int(round(rel / SECTOR)) & 7
        if k == G.E_DRONE:
            return A.DRONE + a8, 0.46, e.y - 0.23, col, 0
        if k == G.E_DRUM:
            return A.DRUM + (a8 & 3) * 2 + (int(e.roll * 4) & 1), 0.78, 0.0, col, 0
        if k == G.E_WALKER:
            stride = int(e.walk * 2) & 1
            return A.WALKER + stride * 8 + a8, 1.25, 0.0, col, 0
        if k == G.E_ARM:
            s = e.state
            f = 0 if s == 0 else 1 if s == 1 else (3 if e.flash > 0 else 2)
            return A.ARM + f, 0.62, 0.18, col, 0
        return -1, 0, 0, None, 0
