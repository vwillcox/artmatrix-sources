# Coast Road's road, made a segment at a time just ahead of the car into a ring that
# vec.road() draws from. The road runs in stretches (cliffs, beach, harbour, forest,
# farms, a wind farm, a village, tunnels, bridges), and now and then it forks: one way
# for the coast, the other inland, signposted with pictures. No drawing here.
#
# a segment is 8 ints: curve, height, look, split, then two roadside sprites as (id,
# sideways offset). Distances are world units, 1024 to a segment
import math
import random
from array import array

RING = 256  # segments kept, more than are drawn ahead
MASK = RING - 1
SEGW = 8
UNIT = 1024
RW = 2048  # the road's half width
LANES = (-0.64, 0.0, 0.64)  # lane middles, in road half widths

# look: the ground each side (bits 0-3 left, 4-7 right), what the segment is, the backdrop
TUNNEL, BRIDGE, GATE, START = 256, 512, 1024, 2048
THEME = 8192  # x theme
GRASS, CLIFF, HEATH, BEACH, DUNES, QUAY, TOWN, FIELD, FOREST, WATER, TUBE = range(11)
SEA, HILLS, PEAKS = range(3)

# stretches
CLIFFS, SANDS, HARBOUR, WINDS, WOODS, FARM, VILLAGE, TUNNEL_RUN, BRIDGE_RUN, FORK = range(10)
KIND_NAMES = ("cliffs", "sands", "harbour", "winds", "woods", "farm", "village", "tunnel", "bridge", "fork")
# length range, how hard the bends (world units a segment per segment), hills (segments)
SHAPE = {
    CLIFFS: (90, 170, 34, 5.0),
    SANDS: (80, 150, 18, 1.5),
    HARBOUR: (60, 110, 14, 1.0),
    WINDS: (90, 160, 22, 4.0),
    WOODS: (90, 170, 30, 3.0),
    FARM: (80, 150, 20, 3.0),
    VILLAGE: (50, 90, 12, 1.0),
    TUNNEL_RUN: (30, 60, 10, 0.0),
    BRIDGE_RUN: (24, 40, 4, 0.0),
}
ROUTES = {
    "coast": ((CLIFFS, 4), (SANDS, 3), (HARBOUR, 2), (BRIDGE_RUN, 1), (TUNNEL_RUN, 1), (WINDS, 1)),
    "inland": ((WOODS, 4), (FARM, 2), (WINDS, 2), (VILLAGE, 2), (TUNNEL_RUN, 1), (BRIDGE_RUN, 1)),
    "cliff": ((CLIFFS, 5), (WINDS, 2), (TUNNEL_RUN, 1), (BRIDGE_RUN, 1)),
    "shore": ((SANDS, 4), (HARBOUR, 3), (BRIDGE_RUN, 1), (CLIFFS, 1)),
    "wood": ((WOODS, 5), (TUNNEL_RUN, 1), (VILLAGE, 1), (BRIDGE_RUN, 1)),
    "farm": ((FARM, 3), (WINDS, 3), (VILLAGE, 1), (BRIDGE_RUN, 1)),
}
SIGNS = {"coast": "sign_sea", "inland": "sign_wood", "cliff": "sign_wind", "shore": "sign_town",
         "wood": "sign_wood", "farm": "sign_wind"}
PAIRS = {"mixed": ("coast", "inland"), "night": ("coast", "inland"), "coast": ("cliff", "shore"),
         "forest": ("wood", "farm")}
COASTAL = ("coast", "cliff", "shore")
APPROACH = 34  # segments of signposted road before a fork
SPLIT = 70  # segments over which the other branch peels away
SPLIT_K = 13.0  # how fast (world units a segment squared)
START_AT = 8  # the start line

S = {}  # sprite ids by name, from atlas.py


def setup(atlas):
    S.update(atlas.IDS)


def ease(t):
    return 0.5 - 0.5 * math.cos(math.pi * t)


class Track:
    def __init__(self, scenery, stage_len, rng=None):
        self.rng = rng or random
        self.scenery = scenery if scenery in PAIRS else "mixed"
        self.stage_len = stage_len
        self.seg = array("i", [0] * (RING * SEGW))
        self.made = 0
        self.y = 0.0
        self.route = self.rng.choice(PAIRS[self.scenery])
        self.sea = self.rng.choice((-1, 1))
        self.theme = SEA if self.route in COASTAL else HILLS
        self.kind = None
        self.last_kind = None
        self.left = 0
        self.i = 0
        self.length = 1
        self.sec_left = 0
        self.sec_len = 1
        self.sec_i = 0
        self.sec_c = 0.0
        self.sec_h = 0.0
        self.sec_y0 = 0.0
        self.to_fork = self.rng.randint(2, 3)
        self.forks = []  # [split starts, split ends, side of the other branch, route taken]
        self.gates = []  # absolute segments of the gates still ahead
        g = START_AT
        for k in range(1, 4):
            g += stage_len(k)
            self.gates.append(g)
        self.next_stage = 4
        self.fork_plan = None
        self.lighthouse_done = False
        self.counter = 0
        # the first stretch: a straight start
        self.begin(None)

    # ----------------------------------------------------------- reading the road
    def at(self, a):
        return (a & MASK) * SEGW

    def curve(self, a):
        return self.seg[(a & MASK) * SEGW]

    def height(self, a):
        return self.seg[(a & MASK) * SEGW + 1]

    def look(self, a):
        return self.seg[(a & MASK) * SEGW + 2]

    def split(self, a):
        return self.seg[(a & MASK) * SEGW + 3]

    def theme_at(self, a):
        return (self.look(a) >> 13) & 7

    def fork_near(self, a, ahead=140):
        # the fork the car at segment a is coming to or is in, if any
        for f in self.forks:
            if f[1] > a and f[0] - APPROACH - ahead < a:
                return f
        return None

    def ensure(self, a):
        # makes the road up to segment a
        while self.made <= a:
            self.make()
        while self.forks and self.forks[0][1] < self.made - RING:
            self.forks.pop(0)

    # ------------------------------------------------------------- making it
    def gate_soon(self, n):
        a = self.made
        for g in self.gates:
            if a - 4 <= g <= a + n + 6:
                return True
        return False

    def begin(self, kind):
        # starts the next stretch
        rng = self.rng
        if kind is None:
            if self.last_kind is None:
                kind = SANDS if self.route in COASTAL else FARM
            elif self.to_fork <= 0 and not self.gate_soon(APPROACH + SPLIT + 30):
                kind = FORK
            else:
                choices = ROUTES[self.route]
                total = sum(w for k, w in choices)
                for _ in range(8):
                    r = rng.random() * total
                    for k, w in choices:
                        r -= w
                        if r <= 0:
                            kind = k
                            break
                    if kind in (TUNNEL_RUN, BRIDGE_RUN) and (self.gate_soon(SHAPE[kind][1]) or
                                                             self.last_kind in (TUNNEL_RUN, BRIDGE_RUN)):
                        kind = None
                        continue
                    if kind != self.last_kind or kind in (CLIFFS, WOODS):
                        break
                if kind is None:
                    kind = WOODS if self.route in ("inland", "wood", "farm") else CLIFFS
        self.kind = kind
        self.i = 0
        if kind == FORK:
            self.to_fork = rng.randint(3, 5)
            left, right = PAIRS[self.scenery]
            if rng.random() < 0.5:
                left, right = right, left
            side = rng.choice((-1, 1))  # the way taken
            self.fork_plan = (left, right, side)
            self.length = APPROACH + SPLIT
            start = self.made + APPROACH
            self.forks.append([start, start + SPLIT, -side, right if side > 0 else left])
            self.sec_left = 0
        else:
            self.to_fork -= 1
            lo, hi, bend, hill = SHAPE[kind]
            self.length = rng.randint(lo, hi) if self.last_kind is not None else 40
            if kind in (CLIFFS, SANDS, HARBOUR):
                self.theme = SEA
            elif kind == WOODS:
                self.theme = PEAKS
            elif kind in (FARM, VILLAGE):
                self.theme = HILLS
            elif kind == WINDS:
                self.theme = SEA if self.route in COASTAL else HILLS
            self.lighthouse_done = False
            self.sec_left = 0
        self.left = self.length
        self.last_kind = kind

    def section(self):
        # the next bend (or straight) and hill within the stretch
        rng = self.rng
        kind = self.kind
        if kind == FORK:
            n = self.left
            c = 0.0
            h = 0.0
        else:
            lo, hi, bend, hill = SHAPE[kind]
            n = min(self.left, rng.randint(24, 60))
            if self.left - n < 16:
                n = self.left
            if self.last_kind is None and self.made < 60:
                c = 0.0
                h = 0.0
            else:
                c = 0.0 if rng.random() < 0.25 else rng.uniform(0.35, 1.0) * bend * rng.choice((-1, 1))
                h = rng.uniform(-hill, hill) * min(1.0, n / 50)
                if self.y + h > 8:
                    h = -abs(h)
                elif self.y + h < -8:
                    h = abs(h)
        self.sec_len = n
        self.sec_left = n
        self.sec_i = 0
        self.sec_c = c
        self.sec_h = h * UNIT
        self.sec_y0 = self.y

    def make(self):
        if self.left <= 0:
            self.begin(None)
        if self.sec_left <= 0:
            self.section()
        a = self.made
        t = (self.sec_i + 0.5) / self.sec_len
        curve = self.sec_c * math.sin(math.pi * t)
        self.y = self.sec_y0 + self.sec_h * ease((self.sec_i + 1) / self.sec_len)
        kind = self.kind
        split = 0
        sa = oa = sb = ob = 0
        if kind == FORK:
            left, right, side = self.fork_plan
            look = HEATH | (HEATH << 4)
            j = self.i - APPROACH
            if j >= 0:
                # past the gore, the way taken bends gently off; the other branch peels away
                look = GRASS | (GRASS << 4)
                split = int(-side * SPLIT_K * j * j)
                curve = side * 9.0 * math.sin(math.pi * min(1.0, j / SPLIT))
            elif self.i == 6:
                sa, oa = S[SIGNS[left]], -int(1.6 * RW)
                sb, ob = S[SIGNS[right]], int(1.6 * RW)
            elif self.i % 5 == 2 and self.i > 10:
                sa, oa = S["post"], -int(1.25 * RW)
                sb, ob = S["post"], int(1.25 * RW)
            if j == SPLIT - 1:
                self.route = right if side > 0 else left
                if self.route in COASTAL:
                    self.sea = side
        else:
            look, sa, oa, sb, ob = self.scenery_for(kind, curve)
        look |= self.theme * THEME
        if kind == TUNNEL_RUN:
            look |= TUNNEL
        elif kind == BRIDGE_RUN:
            look |= BRIDGE
        if a == START_AT:
            look |= START | GATE
            sa = sb = 0
        while self.gates and self.gates[0] < a - 2 * RING:
            self.gates.pop(0)
        for g in self.gates:
            if g == a:
                look |= GATE
                sa = sb = 0
        if self.gates and self.gates[-1] < a + 400:
            self.gates.append(self.gates[-1] + self.stage_len(self.next_stage))
            self.next_stage += 1
        o = (a & MASK) * SEGW
        seg = self.seg
        seg[o] = int(curve)
        seg[o + 1] = int(self.y)
        seg[o + 2] = look
        seg[o + 3] = split
        seg[o + 4] = sa
        seg[o + 5] = oa
        seg[o + 6] = sb
        seg[o + 7] = ob
        self.made = a + 1
        self.i += 1
        self.left -= 1
        self.sec_i += 1
        self.sec_left -= 1
        self.counter += 1

    def scenery_for(self, kind, curve):
        # the ground either side and up to two roadside things: (look, left thing, its
        # offset, right thing, its offset), offsets signed world units
        rng = self.rng
        r = rng.random
        i = self.i
        sea = self.sea
        lt = lo = rt = ro = 0  # left and right things, and how far out (road half widths)
        if kind in (CLIFFS, SANDS, HARBOUR):
            st = so = gt = go = 0  # on the sea side, on the land side
            if kind == CLIFFS:
                look = (CLIFF | (HEATH << 4)) if sea < 0 else (HEATH | (CLIFF << 4))
                if i % 7 == 3 and r() < 0.8:
                    gt, go = rng.choice((S["bush"], S["rock"], S["heather"], S["bush"], S["tuft"])), rng.uniform(1.35, 2.8)
                elif i % 6 == 0:
                    gt, go = S["post"], 1.25
                if not self.lighthouse_done and i > self.length // 3 and r() < 0.08:
                    self.lighthouse_done = True
                    st, so = S["lighthouse"], rng.uniform(3.4, 4.6)
                elif i % 19 == 11 and r() < 0.6:
                    st, so = S["stack"], rng.uniform(4.0, 7.5)
                elif i % 6 == 0:
                    st, so = S["post"], 1.25
            elif kind == SANDS:
                look = (BEACH | (DUNES << 4)) if sea < 0 else (DUNES | (BEACH << 4))
                if (i // 12) % 3 == 1 and i % 2 == 0:
                    st, so = rng.choice((S["hut0"], S["hut1"], S["hut2"])), 1.55
                elif i % 17 == 5 and r() < 0.7:
                    st, so = S["yacht"], rng.uniform(5.0, 9.0)
                if i % 5 == 1 and r() < 0.7:
                    gt, go = rng.choice((S["tuft"], S["heather"], S["tuft"])), rng.uniform(1.3, 2.4)
            else:
                look = (QUAY | (TOWN << 4)) if sea < 0 else (TOWN | (QUAY << 4))
                if i % 3 == 0:
                    gt, go = rng.choice((S["cottage0"], S["cottage1"], S["cottage2"], S["cottage3"])), rng.uniform(1.7, 1.9)
                elif i % 6 == 1:
                    gt, go = S["lamp"], 1.22
                if i % 5 == 2 and r() < 0.8:
                    st, so = S["boat"], rng.uniform(1.75, 2.8)
                elif i % 6 == 4:
                    st, so = S["lamp"], 1.22
            if sea < 0:
                lt, lo, rt, ro = st, so, gt, go
            else:
                lt, lo, rt, ro = gt, go, st, so
        elif kind == WINDS:
            coastal = self.route in COASTAL
            look = (HEATH | (HEATH << 4)) if coastal else (FIELD | (FIELD << 4))
            if i % 13 == 6:
                if r() < 0.5:
                    lt, lo = S["turbine"], rng.uniform(2.6, 6.0)
                else:
                    rt, ro = S["turbine"], rng.uniform(2.6, 6.0)
            elif i % 3 == 0:
                hedge = S["heather"] if coastal else S["hedge"]
                lt, lo = hedge, rng.uniform(1.35, 1.6)
                rt, ro = hedge, rng.uniform(1.35, 1.6)
        elif kind == WOODS:
            look = FOREST | (FOREST << 4)
            if i % 2 == 0 or r() < 0.4:
                lt, lo = (S["pine"] if r() < 0.75 else S["tree"]), rng.uniform(1.3, 3.0)
                rt, ro = (S["pine"] if r() < 0.75 else S["tree"]), rng.uniform(1.3, 3.0)
        elif kind == FARM:
            look = FIELD | (FIELD << 4)
            if i % 2 == 0:
                lt, lo = S["hedge"], 1.35
                rt, ro = S["hedge"], 1.35
            if i % 9 == 4 and r() < 0.6:
                lt, lo = S["tree"], rng.uniform(1.6, 3.2)
            if i % 31 == 15:
                rt, ro = S["barn"], rng.uniform(2.6, 4.0)
        elif kind == VILLAGE:
            look = TOWN | (TOWN << 4)
            if i % 3 == 0:
                lt, lo = rng.choice((S["cottage0"], S["cottage1"], S["cottage2"], S["cottage3"])), rng.uniform(1.7, 1.9)
                rt, ro = rng.choice((S["cottage0"], S["cottage1"], S["cottage2"], S["cottage3"])), rng.uniform(1.7, 1.9)
            elif i % 6 == 1:
                lt, lo = S["lamp"], 1.22
                rt, ro = S["lamp"], 1.22
        elif kind == TUNNEL_RUN:
            look = TUBE | (TUBE << 4)
        else:  # a bridge over an inlet
            look = WATER | (WATER << 4)
            if i % 9 == 4 and r() < 0.5:
                lt, lo = (S["boat"] if r() < 0.5 else S["yacht"]), rng.uniform(3.0, 7.0)
        # bends: arrows on the outside of the sharp ones
        if abs(curve) > 22 and i % 3 == 0 and kind not in (TUNNEL_RUN, BRIDGE_RUN):
            if curve > 0:
                lt, lo = S["chev_r"], 1.3
            else:
                rt, ro = S["chev_l"], 1.3
        return look, lt, -int(lo * RW), rt, int(ro * RW)
