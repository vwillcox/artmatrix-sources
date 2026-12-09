# what each ship can do, what can be bought for one, and the lasers. the shapes are in
# hulls.py (made by tools/shipyard.py)

# name: (label, top speed u/s, acceleration u/s/s, pitch rad/s, roll rad/s, shields,
#        hull, cargo t, missile racks, price, sold where tech is at least)
TYPES = {
    "wren": ("Wren", 230, 110, 1.55, 2.6, 70, 90, 14, 2, 3500, 1),
    "heron": ("Heron", 215, 95, 1.4, 2.3, 100, 150, 36, 3, 11000, 5),
    "kestrel": ("Kestrel", 300, 150, 2.1, 3.2, 130, 120, 10, 4, 14000, 8),
    "dray": ("Dray", 170, 70, 1.1, 1.8, 150, 280, 80, 2, 26000, 7),
    "shrike": ("Shrike", 275, 140, 1.95, 3.0, 110, 130, 22, 4, 17000, 6),
    "gadfly": ("Gadfly", 285, 150, 1.7, 2.8, 40, 55, 4, 1, 0, 99),
    "lancer": ("Lancer", 320, 160, 2.15, 3.2, 160, 160, 6, 4, 0, 99),
    "bulwark": ("Bulwark", 130, 40, 0.5, 0.8, 220, 520, 220, 0, 0, 99),
    "hollower": ("Hollower", 330, 170, 2.3, 3.4, 230, 190, 0, 2, 0, 99),
    "pod": ("Escape pod", 160, 120, 2.0, 2.0, 0, 30, 0, 0, 0, 99),
}
LABEL, SPEED, ACCEL, PITCH, ROLL, SHIELD, HULL, CARGO, RACKS, PRICE, TECH = range(11)

# what a commander might move up to, in rough order of ambition
SHIPYARD = ("heron", "kestrel", "shrike", "dray")

# lasers: label, damage a shot, seconds between shots, range, colour
LASERS = (
    ("Pulse laser", 9, 0.34, 900, (255, 80, 70)),
    ("Beam laser", 14, 0.28, 1000, (90, 255, 140)),
    ("Lance laser", 22, 0.24, 1100, (120, 200, 255)),
    ("Violet ray", 17, 0.3, 1000, (230, 90, 255)),
)

# equipment: key, label, price, tech needed
EQUIPMENT = (
    ("pod", "Escape pod", 300, 2),
    ("bay", "Cargo bay +10t", 450, 3),
    ("decoys", "Decoy launcher", 350, 4),
    ("scoop", "Fuel scoop", 550, 5),
    ("beam", "Beam laser", 1600, 6),
    ("booster", "Shield booster", 1900, 8),
    ("autodock", "Auto-dock", 1300, 9),
    ("tanks", "Long-range tanks", 2200, 9),
    ("lance", "Lance laser", 5200, 11),
)
MISSILE_PRICE = 40
MISSILE_DAMAGE = 70

# ranks by kills: own names
RANKS = ((0, "Greenhorn"), (6, "Spacer"), (18, "Navigator"), (45, "Veteran"),
         (110, "Ace"), (260, "Legend"))


def rank(kills):
    name = RANKS[0][1]
    for need, label in RANKS:
        if kills >= need:
            name = label
    return name


def build_meshes(pico3d, array, hull):
    # two meshes from a design: the lit hull, and the faces that glow (or None)
    v = hull["v"]
    out = []
    for glow in (0, 1):
        pos, nor, col, idx = array("f"), array("f"), array("I"), array("H")
        for c, g, nx, ny, nz, ids in hull["f"]:
            if g != glow:
                continue
            r, gr, b = hull["p"][c]
            packed = (r << 16) | (gr << 8) | b
            first = len(pos) // 3
            for i in ids:
                pos.append(v[i * 3])
                pos.append(v[i * 3 + 1])
                pos.append(v[i * 3 + 2])
                nor.append(nx)
                nor.append(ny)
                nor.append(nz)
                col.append(packed)
            for k in range(1, len(ids) - 1):
                idx.append(first)
                idx.append(first + k)
                idx.append(first + k + 1)
        out.append(pico3d.mesh(pos, idx, normals=nor, colors=col) if len(idx) else None)
    return out


def edges(hull):
    # for the wireframe look: each edge once, with the faces either side of it
    found = {}
    for fi, face in enumerate(hull["f"]):
        ids = face[5]
        for k in range(len(ids)):
            a, b = ids[k], ids[(k + 1) % len(ids)]
            key = (a, b) if a < b else (b, a)
            found.setdefault(key, []).append(fi)
    return [(a, b, fs[0], fs[1] if len(fs) > 1 else fs[0]) for (a, b), fs in found.items()]
