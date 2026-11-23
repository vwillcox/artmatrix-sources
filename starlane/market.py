# what each system buys and sells and for how much. a commodity's price follows what the
# system's economy makes (cheap and plentiful) or wants (dear and scarce), its tech level
# for the clever goods, and a daily wobble. the planner works out which cargo to carry
# where: it knows today's prices across its jump range, as any trader listening to the
# market broadcasts would
G = None  # galaxy, set by the plugin


def setup(galaxy):
    global G
    G = galaxy


# name, base price, how much the price wanders day to day, then the effect of each
# economy (Farming, Industrial, Mining, High tech, Refinery, Resort): below zero they
# make it, above zero they want it
GOODS = (
    ("Grain", 8, 0.10, (-1.0, 0.6, 0.8, 0.5, 0.6, 0.4)),
    ("Textiles", 14, 0.08, (-0.7, -0.3, 0.5, 0.3, 0.3, 0.6)),
    ("Spices", 24, 0.18, (-0.9, 0.3, 0.3, 0.4, 0.3, 0.9)),
    ("Medicine", 48, 0.12, (0.7, -0.3, 0.8, -0.9, 0.5, 0.3)),
    ("Machinery", 60, 0.08, (0.8, -1.0, 0.9, -0.4, 0.6, 0.3)),
    ("Electronics", 78, 0.10, (0.6, -0.3, 0.6, -1.0, 0.5, 0.7)),
    ("Alloys", 34, 0.10, (0.3, -0.4, -0.2, 0.8, -0.9, 0.2)),
    ("Ore", 12, 0.12, (0.0, 0.8, -1.0, 0.3, 0.9, 0.0)),
    ("Fuel cells", 20, 0.15, (0.5, -0.2, 0.6, 0.4, -1.0, 0.5)),
    ("Luxuries", 95, 0.14, (0.3, -0.3, 0.6, -0.5, 0.4, 1.0)),
    ("Robots", 125, 0.10, (0.7, -0.4, 0.9, -0.8, 0.6, 0.2)),
    ("Arms", 80, 0.22, (0.2, -0.6, 0.4, -0.3, 0.2, 0.3)),
    ("Relics", 160, 0.25, (0.4, 0.3, -0.6, 0.6, 0.3, 1.0)),
)
GRAIN, TEXTILES, SPICES, MEDICINE, MACHINERY, ELECTRONICS, ALLOYS, ORE, FUEL_CELLS, \
    LUXURIES, ROBOTS, ARMS, RELICS = range(13)
CLEVER = (MEDICINE, ELECTRONICS, ROBOTS)
# governments that ban arms, and that want them
BANS_ARMS = (4, 6, 7)
WANTS_ARMS = (0, 1, 2)

FUEL_PRICE = 3  # a light year


def wobble(system, good, day):
    # a smooth -1..1 wander: two days' random values blended
    a = G.Rand(G.mix(system.key, good, day)).f() * 2 - 1
    b = G.Rand(G.mix(system.key, good, day + 1)).f() * 2 - 1
    return (a + b) * 0.5


def effect(system, good):
    e = GOODS[good][3][system.economy]
    if good == ARMS:
        if system.government in WANTS_ARMS:
            e += 0.7
        if system.government in BANS_ARMS:
            e += 0.5  # only on the black market
    return e


def price(system, good, day):
    name, base, wander, _ = GOODS[good]
    p = base * (1 + 0.38 * effect(system, good))
    if good in CLEVER:
        p *= 1 + (8 - system.tech) * 0.035
    p *= 1 + wander * wobble(system, good, day)
    return max(1, int(p + 0.5))


def sell_price(system, good, day):
    return max(1, int(price(system, good, day) * 0.94))


def stock(system, good, day):
    e = effect(system, good)
    r = G.Rand(G.mix(system.key, good, day, 3))
    if good in (ROBOTS, ELECTRONICS) and system.tech < 5:
        return 0
    if good == RELICS and e > -0.3:
        return r.i(2)
    if good == ARMS and system.government in BANS_ARMS:
        return 0
    if e < -0.2:
        return int(12 - 40 * e + r.i(12))
    if e < 0.5:
        return 3 + r.i(9)
    return r.i(4)


def board(system, day):
    # the market as shown: (good, price to buy, price to sell, stock)
    return [(g, price(system, g, day), sell_price(system, g, day), stock(system, g, day))
            for g in range(len(GOODS))]


def illegal(good, system):
    return good == ARMS and system.government in BANS_ARMS


def plan_cargo(here, there, day, credits, space, avoid_illegal=True):
    # the best cargo to buy here for selling there. greedy twice, by margin a tonne (best
    # when the hold is the limit) and by margin per credit (best when money is), keeping
    # whichever earns more
    options = []
    for g in range(len(GOODS)):
        if avoid_illegal and illegal(g, there):
            continue
        have = stock(here, g, day)
        if have <= 0:
            continue
        buy = price(here, g, day)
        margin = sell_price(there, g, day) - buy
        if margin > 0:
            options.append((margin, g, buy, have))
    best, best_profit = [], 0
    for key in (lambda o: o[0], lambda o: o[0] / o[2]):
        options.sort(key=key, reverse=True)
        picks, profit = [], 0
        left_credits, left_space = credits, space
        for margin, g, buy, have in options:
            if left_space <= 0:
                break
            n = min(have, left_space, left_credits // buy)
            if n <= 0:
                continue
            picks.append((g, n, buy))
            left_space -= n
            left_credits -= n * buy
            profit += n * margin
        if profit > best_profit:
            best, best_profit = picks, profit
    return best, best_profit
