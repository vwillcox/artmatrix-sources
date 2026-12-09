# the commander's life between flights: money, cargo, fuel, kit, record and log. when
# docked, visit() sells, repairs, refuels, upgrades, picks where to go next and buys a
# cargo for it, and returns what it did so the screens can show it happening
import json
import random

G = None  # galaxy.py
MK = None  # market.py
S = None  # ships.py

PERSONALITIES = ("trader", "hunter", "miner", "pirate", "explorer")
FIRST_NAMES = ("Ada", "Bram", "Cass", "Dex", "Esme", "Finn", "Gale", "Hux", "Iris", "Juno",
               "Kit", "Lark", "Mira", "Nox", "Orla", "Pike", "Quin", "Rhea", "Sol", "Tam",
               "Una", "Vale", "Wren", "Xan", "Yara", "Zed")
LEGAL = ("Clean", "Offender", "Fugitive")


def setup(galaxy, market, ships):
    global G, MK, S
    G, MK, S = galaxy, market, ships


class Career:
    def __init__(self, name=None, personality="trader", skill="capable", generation=1):
        self.name = name or random.choice(FIRST_NAMES)
        self.personality = personality
        self.skill = skill
        self.generation = generation
        self.credits = 300
        self.ship = "wren"
        self.cargo = [0] * len(MK.GOODS)
        self.paid = [0] * len(MK.GOODS)  # what each tonne held cost
        self.fuel = 7.0
        self.equipment = ["pod"]
        self.missiles = 1
        self.decoys = 0
        self.kills = 0
        self.legal_points = 0
        self.day = 1
        home = G.home()
        self.system = home.key
        self.visited = [home.key]
        self.recent = [home.key]  # the last few stops, repeats and all
        self.log = []
        self.deaths = 0
        self.best = 300
        self.jumps = 0
        self.traded = 0
        self.bounties = 0
        self.hull_share = 1.0
        self.fame = []  # earlier commanders: (name, rank, credits, days)
        self.ready = 0
        self.dest = None  # where the cargo in the hold is going
        self.note("Day 1: %s starts out from %s in a Wren" % (self.name, home.name))

    # ---------------------------------------------------------------- facts
    @property
    def legal(self):
        return 2 if self.legal_points >= 60 else 1 if self.legal_points >= 20 else 0

    def rank(self):
        return S.rank(self.kills)

    def capacity(self):
        return S.TYPES[self.ship][S.CARGO] + (10 if "bay" in self.equipment else 0)

    def used(self):
        return sum(self.cargo)

    def space(self):
        return self.capacity() - self.used()

    def jump_range(self):
        return 10.0 if "tanks" in self.equipment else 7.0

    def laser(self):
        return 2 if "lance" in self.equipment else 1 if "beam" in self.equipment else 0

    def readiness(self):
        # 0 for a stock ship, up to 3 for a well-armed one
        r = self.laser()
        if "booster" in self.equipment:
            r += 1
        if S.TYPES[self.ship][S.SHIELD] >= 110:
            r += 1
        return min(3, r)

    def here(self):
        return G.by_key(self.system)

    def worth(self):
        return self.credits + int(S.TYPES[self.ship][S.PRICE] * 0.5)

    def note(self, text):
        self.log.append(text)
        if len(self.log) > 14:
            self.log.pop(0)

    # ---------------------------------------------------------------- in flight
    def killed(self, body, world):
        role = body.role
        if role in (6, 7, 10):  # rock, can, debris
            return
        self.kills += 1
        if body.bounty and role in (1, 5):
            self.credits += body.bounty
            self.bounties += body.bounty
            self.note("Day %d: bounty %d cr for a %s" % (self.day, body.bounty, body.label))

    def offence(self, level, world):
        before = self.legal
        self.legal_points += 25 * level
        if self.legal > before:
            self.note("Day %d: now %s" % (self.day, LEGAL[self.legal]))

    def lost_ship(self):
        # destroyed, but the pod got away: the insurers replace the ship, its fittings and
        # a new pod, but not the cargo or anything that was fired
        self.deaths += 1
        self.note("Day %d: lost the %s, pod picked up" % (self.day, S.TYPES[self.ship][S.LABEL]))
        self.cargo = [0] * len(MK.GOODS)
        self.paid = [0] * len(MK.GOODS)
        if "pod" not in self.equipment:
            self.equipment.insert(0, "pod")
        self.missiles = 0
        self.decoys = 0
        self.hull_share = 1.0
        self.fuel = self.jump_range()
        self.credits += 150

    def retire(self):
        # no pod: this commander's story ends, and the next begins
        entry = (self.name, self.rank(), self.worth(), self.day)
        fame = (self.fame + [entry])[-8:]
        nxt = Career(None, self.personality, self.skill, self.generation + 1)
        nxt.fame = fame
        nxt.note("In memory of %s (%s, %d cr)" % entry[:3])
        return nxt

    # ---------------------------------------------------------------- docked
    def visit(self, system, world_hull_share=1.0):
        # everything done at a station, in order, for the screens to replay
        out = {"sold": [], "bought": [], "kit": [], "repair": 0, "fuel": 0.0, "fuel_cost": 0,
               "fine": 0, "dest": None, "start": self.credits}
        day = self.day
        self.system = system.key
        self.recent = (self.recent + [system.key])[-6:]
        if system.key not in self.visited:
            self.visited.append(system.key)
            if len(self.visited) > 40:
                self.visited.pop(0)
        self.hull_share = world_hull_share
        # the law
        if self.legal == 2 and system.police > 0.7:
            fine = self.credits // 3
            self.credits -= fine
            self.legal_points = 30
            out["fine"] = fine
            self.note("Day %d: fined %d cr at %s" % (day, fine, system.name))
        # sell what's in the hold
        for g in range(len(MK.GOODS)):
            n = self.cargo[g]
            if n <= 0:
                continue
            if MK.illegal(g, system) and self.personality != "pirate":
                continue
            price = MK.sell_price(system, g, day)
            if MK.illegal(g, system) and random.random() < system.police * 0.5:
                self.legal_points += 25
            self.credits += n * price
            profit = n * (price - self.paid[g])
            self.traded += profit
            out["sold"].append((g, n, price, profit))
            self.cargo[g] = 0
            self.paid[g] = 0
        # repairs and fuel
        if self.hull_share < 1.0:
            cost = int((1.0 - self.hull_share) * S.TYPES[self.ship][S.HULL] * 2)
            cost = min(cost, self.credits)
            self.credits -= cost
            out["repair"] = cost
            self.hull_share = 1.0
        need = self.jump_range() - self.fuel
        if need > 0.05:
            cost = min(self.credits, int(need * MK.FUEL_PRICE + 0.5))
            self.fuel = self.jump_range()
            self.credits -= cost
            out["fuel"] = need
            out["fuel_cost"] = cost
        # kit
        out["kit"] = self.shop(system)
        # where next, and what to carry there
        dest, picks = self.choose(system)
        out["dest"] = dest
        self.dest = dest.key
        for g, n, price in picks:
            self.cargo[g] += n
            self.paid[g] = price
            self.credits -= n * price
            out["bought"].append((g, n, price))
        self.best = max(self.best, self.worth())
        self.legal_points = max(0, self.legal_points - 3)
        out["end"] = self.credits
        self.ready = self.readiness()
        if out["sold"]:
            total = sum(n * p for g, n, p, _ in out["sold"])
            self.note("Day %d: sold %dt at %s for %d cr" % (day, sum(n for g, n, p, _ in out["sold"]), system.name, total))
        return out

    def shop(self, system):
        bought = []
        tech = system.tech
        reserve = 150 + self.capacity() * 12
        p = self.personality
        # a bigger ship, if it's time
        wants = {"trader": ("heron", "dray"), "hunter": ("kestrel",), "miner": ("heron", "dray"),
                 "pirate": ("shrike",), "explorer": ("heron", "kestrel")}[p]
        for ship in wants:
            t = S.TYPES[ship]
            if ship == self.ship or t[S.TECH] > tech:
                continue
            if S.TYPES[self.ship][S.PRICE] >= t[S.PRICE]:
                continue
            cost = t[S.PRICE] - S.TYPES[self.ship][S.PRICE] // 2
            if self.credits > cost + reserve * 2 and self.used() == 0:
                self.credits -= cost
                bought.append((t[S.LABEL], cost))
                self.note("Day %d: bought a %s" % (self.day, t[S.LABEL]))
                self.ship = ship
                return bought
        order = {
            "trader": ("pod", "bay", "decoys", "beam", "booster", "autodock", "scoop", "tanks", "lance"),
            "hunter": ("pod", "beam", "decoys", "booster", "scoop", "lance", "autodock", "tanks", "bay"),
            "miner": ("pod", "scoop", "bay", "beam", "decoys", "booster", "autodock", "tanks", "lance"),
            "pirate": ("scoop", "pod", "beam", "decoys", "booster", "lance", "bay", "autodock", "tanks"),
            "explorer": ("pod", "tanks", "decoys", "beam", "scoop", "booster", "autodock", "bay", "lance"),
        }[p]
        catalogue = {e[0]: e for e in S.EQUIPMENT}
        for key in order:
            if len(bought) >= 2:
                break
            if key in self.equipment:
                continue
            if key == "lance" and "beam" not in self.equipment:
                continue
            _, label, price, need = catalogue[key]
            # the pod is life itself: bought as soon as it can be, with little held back
            if need > tech or self.credits < price + (40 if key == "pod" else reserve):
                continue
            self.credits -= price
            self.equipment.append(key)
            if key == "decoys":
                self.decoys = 3
            bought.append((label, price))
            self.note("Day %d: fitted %s" % (self.day, label))
        racks = S.TYPES[self.ship][S.RACKS]
        want = racks if p in ("hunter", "pirate") else max(1, racks // 2)
        n = 0
        while self.missiles < want and self.credits > S.MISSILE_PRICE + reserve:
            self.missiles += 1
            self.credits -= S.MISSILE_PRICE
            n += 1
        if n:
            bought.append(("Missile x%d" % n, n * S.MISSILE_PRICE))
        if "decoys" in self.equipment and self.decoys < 3 and self.credits > 60 + reserve:
            self.credits -= 20 * (3 - self.decoys)
            self.decoys = 3
        return bought

    def choose(self, here):
        reach = min(self.fuel, self.jump_range())
        options = G.neighbours(here, reach)
        if not options:
            options = G.neighbours(here, self.jump_range())
        p = self.personality
        ready = self.readiness()
        caution = {"trader": 1.0, "explorer": 0.9, "miner": 1.0, "hunter": 0.8 - 0.5 * ready,
                   "pirate": 0.6 - 0.4 * ready}[p]
        if "pod" not in self.equipment:
            caution += 1.0
        keen = min(1.0, ready / 2.0)
        best, best_score, best_picks = None, -1e9, []
        budget = self.credits - 25
        for d in options:
            picks, profit = MK.plan_cargo(here, d, self.day, max(0, budget), self.space(),
                                          avoid_illegal=(p != "pirate"))
            value = sum(n * price for g, n, price in picks)
            score = profit - here.distance(d) * MK.FUEL_PRICE
            score -= d.danger * (value * 0.25 + 160) * caution
            if p == "explorer" and d.key not in self.visited:
                score += 450
            if p == "miner" and d.asteroids:
                score += 300
            if p == "hunter":
                score += d.danger * 420 * keen
            if p == "pirate":
                score += d.danger * 260 * keen
            if d.key in self.visited[-4:]:
                score -= 140
            # a commander who keeps to one run gets restless: the more often lately, the less
            # it appeals, however good the money
            seen = self.recent.count(d.key)
            if seen:
                score -= seen * (90 + 0.22 * max(0, profit))
            if self.legal >= 2:
                score -= d.police * 700
            score += random.uniform(-60, 60)
            if score > best_score:
                best, best_score, best_picks = d, score, picks
        if best is None:
            best = here
        return best, best_picks

    def plan(self):
        # what a fresh visit() returns, for picking up where a saved career left off:
        # nothing bought or sold, the same destination
        dest = G.by_key(self.dest) if self.dest is not None else None
        if dest is None or dest.key == self.system:
            return None
        return {"sold": [], "bought": [], "kit": [], "repair": 0, "fuel": 0.0, "fuel_cost": 0,
                "fine": 0, "dest": dest, "start": self.credits, "end": self.credits}

    def jumped(self, dest):
        d = self.here().distance(dest)
        self.fuel = max(0.0, self.fuel - d)
        self.system = dest.key
        self.day += 1
        self.jumps += 1

    # ---------------------------------------------------------------- saving
    def state(self):
        return {k: getattr(self, k) for k in (
            "name", "personality", "skill", "generation", "credits", "ship", "cargo", "paid",
            "fuel", "equipment", "missiles", "decoys", "kills", "legal_points", "day", "system",
            "visited", "log", "deaths", "best", "jumps", "traded", "bounties", "hull_share", "fame", "dest", "recent")}

    def restore(self, saved):
        for k, v in saved.items():
            if hasattr(self, k):
                setattr(self, k, v)
        if G.by_key(self.system) is None:
            self.system = G.home().key
        if len(self.cargo) != len(MK.GOODS):
            self.cargo = [0] * len(MK.GOODS)
            self.paid = [0] * len(MK.GOODS)
        if self.ship not in S.TYPES:
            self.ship = "wren"
        self.ready = self.readiness()


def save(career, path):
    try:
        with open(path, "w") as f:
            json.dump(career.state(), f)
        return True
    except OSError:
        return False


def load(path, personality, skill):
    c = Career(None, personality, skill)
    try:
        with open(path) as f:
            c.restore(json.load(f))
    except (OSError, ValueError):
        return c, False
    c.personality, c.skill = personality, skill
    return c, True
