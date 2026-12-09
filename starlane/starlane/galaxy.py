# the galaxy: a disc of star systems grown from a seed, a cell at a time, so nothing has
# to be made until the commander's chart or route reaches it. every system's star,
# world, economy, government, tech level, people and a line or two about it come from
# its own little random stream, so the same seed always gives the same galaxy
import math

# light years across a cell, and the galaxy's radius
CELL = 10.0
RADIUS = 125.0
SEED = 0x5EA1A2E


class Rand:
    # xorshift: small, quick and the same in MicroPython and on a PC
    def __init__(self, seed):
        self.s = (seed & 0xFFFFFFFF) or 0x9E3779B9
        for _ in range(3):
            self.next()

    def next(self):
        x = self.s
        x ^= (x << 13) & 0xFFFFFFFF
        x ^= x >> 17
        x ^= (x << 5) & 0xFFFFFFFF
        self.s = x
        return x

    def f(self):
        return (self.next() & 0xFFFFFF) / 16777216

    def i(self, n):
        return self.next() % n

    def pick(self, seq):
        return seq[self.next() % len(seq)]

    # the names random.Random uses, for code that runs on both
    def random(self):
        return self.f()

    def uniform(self, a, b):
        return a + (b - a) * self.f()

    def randrange(self, a, b=None):
        if b is None:
            a, b = 0, a
        return a + self.next() % (b - a)

    def weighted(self, weights):
        roll = self.f() * sum(weights)
        for i, w in enumerate(weights):
            roll -= w
            if roll < 0:
                return i
        return len(weights) - 1


def mix(*values):
    h = SEED
    for v in values:
        h = (h ^ (v & 0xFFFFFFFF)) * 0x01000193 & 0xFFFFFFFF
        h ^= h >> 13
    return h


# stars: name, colour, weight
STARS = (
    ("red dwarf", (255, 120, 80), 34),
    ("orange star", (255, 176, 96), 25),
    ("yellow star", (255, 236, 170), 22),
    ("white star", (236, 242, 255), 13),
    ("blue giant", (150, 186, 255), 6),
)

# worlds: name, the economies that suit them, weight
WORLDS = (
    ("temperate", (0, 4, 5), 14),
    ("ocean", (0, 5), 9),
    ("desert", (2, 1), 12),
    ("ice", (2, 3), 10),
    ("jungle", (0, 5), 8),
    ("volcanic", (4, 2), 9),
    ("barren", (2, 1, 3), 14),
    ("toxic", (1, 4), 9),
    ("gas giant", (4, 3), 15),
)
VARIANTS = 3

ECONOMIES = ("Farming", "Industrial", "Mining", "High tech", "Refinery", "Resort")

# governments: name, danger (0 safe .. 1 lawless), police presence
GOVERNMENTS = (
    ("Lawless", 0.92, 0.0),
    ("Clan holdings", 0.66, 0.2),
    ("Syndicate", 0.55, 0.3),
    ("Junta", 0.32, 0.85),
    ("Theocracy", 0.3, 0.55),
    ("Corporate", 0.24, 0.6),
    ("Collective", 0.18, 0.5),
    ("Commonwealth", 0.12, 0.75),
)

# made-up syllables for names
FIRST = ("ka", "ve", "tor", "ul", "mi", "sar", "be", "qua", "zo", "an", "dre", "o", "ty",
         "fen", "lu", "es", "gal", "ir", "no", "pha", "se", "xo", "ar", "hel", "ny", "cor",
         "vi", "ri", "jo", "ta", "em", "wy")
MIDDLE = ("ra", "li", "no", "va", "te", "si", "lo", "de", "ma", "ri", "za", "ne", "qui",
          "ber", "tal", "mon")
LAST = ("s", "n", "th", "ra", "is", "on", "ar", "ia", "ex", "um", "or", "et", "a", "eon",
        "ix", "ul", "ane", "ost", "ova", "ell")
TAGS = (" Prime", " Reach", " Minor", " Gate", " Major")

# words for the line about each system
ADJ = ("singing", "drifting", "ancient", "luminous", "restless", "fragrant", "mile-high",
       "crystal", "copper", "endless", "whispering", "violet", "frozen", "floating",
       "terraced", "upside-down", "humming", "storm-swept")
PLACES = ("glaciers", "forests", "salt flats", "canyons", "sea farms", "sky gardens",
          "ruins", "geysers", "dunes", "coral towers", "monasteries", "racetracks",
          "observatories", "night markets", "lighthouses", "orbital mirrors")
BEASTS = ("cloud whales", "sand eels", "glass beetles", "tree crabs", "sky jellies",
          "moss bears", "sunbirds", "rock hounds", "lantern moths", "marsh dragons")
FOODS = ("spiced kelp", "blue tea", "fried lichen", "fire melons", "smoked comet ice",
         "pickled moon-roots", "honey worms", "sour star-fruit")
HABITS = ("dancing", "poetry", "zero-g racing", "chess", "gardening", "storytelling",
          "brewing", "kite flying")
WARNINGS = ("the {b}", "the weather", "the tax inspectors", "the tea", "the local customs",
            "the {b} in the spaceport")


class System:
    def __init__(self, cx, cy, k):
        self.key = ((cx + 64) << 9) | ((cy + 64) << 2) | k
        r = Rand(mix(cx, cy, k, 7))
        self.x = (cx + r.f()) * CELL
        self.y = (cy + r.f()) * CELL
        self.star = r.weighted([s[2] for s in STARS])
        self.world = r.weighted([w[2] for w in WORLDS])
        self.variant = r.i(VARIANTS)
        suits = WORLDS[self.world][1]
        self.economy = suits[r.i(len(suits))] if r.f() < 0.8 else r.i(len(ECONOMIES))
        self.government = r.i(len(GOVERNMENTS))
        tech = 3 + r.i(7) + (4 if self.economy == 3 else 0) + (2 if self.economy == 1 else 0)
        tech -= 2 if self.government < 2 else 0
        self.tech = max(1, min(15, tech))
        world = WORLDS[self.world][0]
        crowd = 0.15 if world in ("barren", "toxic", "gas giant", "volcanic") else 1.0
        self.population = round((0.05 + r.f() ** 2 * 9) * crowd + self.tech * 0.05, 2)
        self.asteroids = world in ("barren", "volcanic", "ice") or self.economy == 2 or r.f() < 0.15
        self.name = make_name(r)
        self.lore = r.next()
        self.sun_seed = r.next()

    @property
    def danger(self):
        return GOVERNMENTS[self.government][1]

    @property
    def police(self):
        return GOVERNMENTS[self.government][2]

    def distance(self, other):
        return math.sqrt((self.x - other.x) ** 2 + (self.y - other.y) ** 2)

    def describe(self):
        return describe(self)

    def texture_name(self):
        return "%s_%d" % (WORLDS[self.world][0].replace(" ", "_"), self.variant)


def make_name(r):
    name = r.pick(FIRST)
    if r.f() < 0.55:
        name += r.pick(MIDDLE)
    name += r.pick(LAST)
    name = name[0].upper() + name[1:]
    if r.f() < 0.07:
        name += r.pick(TAGS)
    return name


def describe(system):
    r = Rand(system.lore)
    beast = r.pick(BEASTS)
    lines = []
    kind = r.i(4)
    if kind == 0:
        lines.append("Known for its %s %s." % (r.pick(ADJ), r.pick(PLACES)))
    elif kind == 1:
        lines.append("Home of the %s %s." % (r.pick(ADJ), beast))
    elif kind == 2:
        lines.append("Famous for %s %s and %s." % (r.pick(ADJ), r.pick(PLACES), r.pick(FOODS)))
    else:
        lines.append("A quiet world of %s %s." % (r.pick(ADJ), r.pick(PLACES)))
    kind = r.i(3)
    if kind == 0:
        lines.append("Its people love %s and %s." % (r.pick(HABITS), r.pick(FOODS)))
    elif kind == 1:
        lines.append("Visitors are warned about %s." % r.pick(WARNINGS).replace("{b}", beast))
    else:
        lines.append("Try the %s." % r.pick(FOODS))
    return " ".join(lines)


def density(cx, cy):
    # spiral arms on a disc that thins out to the edge, with a crowded core
    x, y = (cx + 0.5) * CELL, (cy + 0.5) * CELL
    r = math.sqrt(x * x + y * y)
    if r > RADIUS:
        return 0.0
    angle = math.atan2(y, x)
    arm = 0.5 + 0.5 * math.cos(2 * (angle - 0.028 * r))
    d = (2.3 + 3.0 * arm * arm) * (1 - (r / RADIUS) ** 4)
    if r < 30:
        d += 1.2 * (1 - r / 30)
    return d


_cells = {}


def cell(cx, cy):
    found = _cells.get((cx, cy))
    if found is None:
        r = Rand(mix(cx, cy, 1))
        count = min(4, int(density(cx, cy) + r.f()))
        found = [System(cx, cy, k) for k in range(count)]
        if len(_cells) > 400:
            _cells.clear()
        _cells[(cx, cy)] = found
    return found


def by_key(key):
    cx = (key >> 9) - 64
    cy = ((key >> 2) & 127) - 64
    k = key & 3
    systems = cell(cx, cy)
    return systems[k] if k < len(systems) else None


def around(x, y, reach):
    # every system within reach light years of (x, y)
    found = []
    c0, c1 = int(math.floor((x - reach) / CELL)), int(math.floor((x + reach) / CELL))
    r0, r1 = int(math.floor((y - reach) / CELL)), int(math.floor((y + reach) / CELL))
    reach2 = reach * reach
    for cx in range(c0, c1 + 1):
        for cy in range(r0, r1 + 1):
            for s in cell(cx, cy):
                if (s.x - x) ** 2 + (s.y - y) ** 2 <= reach2:
                    found.append(s)
    return found


def neighbours(system, reach):
    return [s for s in around(system.x, system.y, reach) if s.key != system.key]


def home():
    # where a new commander starts: a busy, safe-ish, well-off system part way out
    best, score = None, -1e9
    for s in around(RADIUS * 0.5, 0.0, 25):
        sc = s.tech + (6 if s.danger < 0.35 else 0) + len(neighbours(s, 7.0)) * 3
        if sc > score:
            best, score = s, sc
    return best


def route(start, goal, reach, limit=600):
    # fewest jumps from start to goal with jumps no longer than reach: a breadth-first
    # search that only looks a little way past the straight line
    if start.key == goal.key:
        return [start]
    seen = {start.key: None}
    frontier = [start]
    width = start.distance(goal) + reach * 2
    looked = 0
    while frontier and looked < limit:
        nxt = []
        for s in frontier:
            for n in neighbours(s, reach):
                if n.key in seen:
                    continue
                if n.distance(goal) > width:
                    continue
                seen[n.key] = s
                looked += 1
                if n.key == goal.key:
                    path = [n]
                    back = s
                    while back is not None:
                        path.append(back)
                        back = seen[back.key]
                    path.reverse()
                    return path
                nxt.append(n)
        frontier = nxt
    return None
