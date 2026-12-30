# New Year Countdown: the time left to midnight on New Year's Eve in neon over a night city
# (the board's time zone says which, or the setting),
# with ten rockets waiting along the front, one in each of the last ten CheerLights colours
# (cheerlights.com). The last 30 seconds fill the panel, stepping up at 20, 10 and 5; from 10
# a fuse is lit each second, the oldest colour first and the newest last. At midnight all ten
# go up, and fireworks in those colours play over the new year.
import io
import json
import math
import random
import time
from array import array

from plugin_config import plugin_config

try:
    import timezones  # the firmware's: the board's clock is UTC, its zone is in the settings
except ImportError:
    timezones = None

NAME = "new_year_countdown"
HERE = __name__
K = __import__(HERE + "/kern")
FONT = __import__(HERE + "/font")
FEED = __import__(HERE + "/feed").get()

cfg = plugin_config(NAME, {"stay": "on", "demo": "off", "city": "auto"})
stay = cfg["stay"] != "off"  # hold the rotation here over midnight
demo = cfg["demo"] == "on"  # the last half minute and the fireworks, now

# the skylines in cities.bin (tools/cities.py), for the settings page
CITIES = (
    ("UK and Ireland", "london edinburgh glasgow cardiff belfast dublin"),
    ("United States", "new_york washington chicago denver las_vegas san_francisco seattle honolulu"),
    ("Canada", "toronto montreal vancouver"),
    ("Australia and New Zealand", "sydney melbourne brisbane auckland"),
    ("Spain and Portugal", "barcelona madrid lisbon"),
    ("Europe", "paris amsterdam berlin rome athens istanbul moscow"),
    ("Africa and the Middle East", "cairo cape_town dubai"),
    ("Asia", "agra singapore shanghai tokyo"),
    ("Latin America", "mexico_city rio"),
)
# the firmware's time zones with a skyline of their own; "city" for the rest. A zone can be
# many places (one is all of the UK, Ireland and Portugal), so the best known stands for it
# until another is picked
ZONE_CITY = {"uk": "london", "central_europe": "paris", "eastern_europe": "athens", "moscow": "moscow",
             "eastern": "new_york", "central": "chicago", "mountain": "denver", "pacific": "san_francisco",
             "hawaii": "honolulu", "mexico": "mexico_city", "brazil": "rio", "egypt": "cairo",
             "south_africa": "cape_town", "gulf": "dubai", "india": "agra", "china": "shanghai", "japan": "tokyo",
             "sydney": "sydney", "brisbane": "brisbane", "nz": "auckland"}


def city_known(name):
    return name in ("auto", "city") or any([name in keys.split() for _group, keys in CITIES])


city_choice = cfg["city"] if city_known(cfg["city"]) else "auto"


def option(key, label):
    return '<option value="%s"%s>%s</option>' % (key, " selected" if key == city_choice else "", label)


def title(key):
    return " ".join([w[0].upper() + w[1:] for w in key.split("_")])


city_options = option("auto", "Match my time zone") + "".join(
    ['<optgroup label="%s">%s</optgroup>' % (group, "".join([option(k, title(k)) for k in keys.split()]))
     for group, keys in CITIES]) + option("city", "Any city")

COUNT = 10  # the rockets, and the colours
BACK = 1500  # ms without a frame that means it went off screen and came back
CLOCK_SET = 1735689600  # 2025-01-01: a board clock before this hasn't been set yet
STAY_BEFORE = 600  # s before midnight from which it stays on screen
STAY_AFTER = 180  # and s after it
DEMO_FROM = 33000  # ms before midnight the demo starts
DEMO_SHOW = 26000  # ms of fireworks in it
WAITING = (255, 190, 110)  # warm white, until the first colour is known
TICKS = 30  # round the ring, one a second

# ---- art -------------------------------------------------------------------------------
PAL = bytearray(1024)
IDX = bytearray(16384)
SKY = bytearray(16384)  # how much of the sky's light each pixel takes: 0 in the city
SDF = bytearray(22400)
BG = bytearray(65536)
WORK = bytearray(65536)  # the sparks' light and its fading trails


def unpack(data, bufs):
    try:
        import deflate

        z = deflate.DeflateIO(io.BytesIO(data), deflate.ZLIB)
    except ImportError:  # on a PC
        import zlib

        z = io.BytesIO(zlib.decompress(data))
    for buf in bufs:
        mv = memoryview(buf)
        n = 0
        while n < len(mv):
            k = z.readinto(mv[n:])
            if not k:
                raise OSError("art cut short")
            n += k


with open(HERE + "/art.bin", "rb") as _f:
    unpack(_f.read(), (SDF,))

city_now = None


def load_city():
    # the skyline for the setting, or for the board's time zone, if it isn't the one loaded
    global city_now
    want = city_choice
    if want == "auto":
        try:
            import config

            want = ZONE_CITY.get(config.time_zone, "city")
        except (ImportError, AttributeError):
            want = "city"
    if want == city_now:
        return
    with open(HERE + "/cities.bin", "rb") as f:
        n = f.read(1)[0]
        at = 1 + 20 * n
        for _ in range(n):
            row = f.read(20)
            size = int.from_bytes(row[16:20], "little")
            if row[:16].decode().strip() == want:
                break
            at += size
        else:
            raise ValueError("no skyline " + want)
        f.seek(at)
        unpack(f.read(size), (PAL, IDX, SKY))
    K.compose(BG, PAL, IDX, SKY, 0, 0, 0)
    city_now = want


load_city()

# the neon by distance from the tube's middle, 16 steps to a pixel
CORE = bytearray(256)
HALO = bytearray(256)
HIDE = bytearray(256)
for _i in range(256):
    _d = _i / 16
    CORE[_i] = int(150 * max(0.0, 1 - _d / 2.2))
    HALO[_i] = 255 if _d < 2.8 else int(max(255 * (3.8 - _d), 95 * max(0.0, 1 - _d / 11) ** 2))
    HIDE[_i] = int(255 * max(0.0, min(1.0, 1.6 - _d / 5)))
LUT = array("i", [0] * 256)


def soft(radius):
    size = 2 * radius + 1
    spr = bytearray(size * size)
    for y in range(size):
        for x in range(size):
            d = math.sqrt((x - radius) ** 2 + (y - radius) ** 2) / (radius + 0.5)
            if d < 1:
                spr[y * size + x] = int(255 * (1 - d) ** 1.6)
    return spr


GLOW2 = soft(2)
GLOW8 = soft(8)

# a rocket, 7 x 17: cover and shade (192 up is a highlight) for kern.paint
ROCKET_W, ROCKET_H = 7, 17
_ART = ("...o...", "..ooo..", "..oOo..", ".ooOoo.", ".wwwww.", ".oOood.", ".oOood.", ".oOood.", ".wwwww.",
        ".oOood.", "ooOoodd", "o.ood.d", "...s...", "...s...", "...s...", "...s...", "...s...")
_SHADE = {"o": 175, "O": 215, "d": 95, "w": 250, "s": 70}
ROCKET = bytearray(ROCKET_W * ROCKET_H * 2)
for _y, _row in enumerate(_ART):
    for _x, _c in enumerate(_row):
        if _c != ".":
            ROCKET[(_y * ROCKET_W + _x) * 2] = 255
            ROCKET[(_y * ROCKET_W + _x) * 2 + 1] = _SHADE[_c]
ROCKET_Y = 109  # the top of one standing
RING = [(64 + int(48.5 * math.sin(i * 2 * math.pi / TICKS) + 48.5 + 0.5) - 48,
         52 - int(48.5 * math.cos(i * 2 * math.pi / TICKS) + 48.5 + 0.5) + 48) for i in range(TICKS)]


def rocket_x(i):
    return 10 + i * 12


def word(rgb, k=256):
    return ((rgb[0] * k >> 8) | ((rgb[1] * k >> 8) << 8) | ((rgb[2] * k >> 8) << 16)) - 16777216


def lighten(rgb, k):
    return tuple([c + ((255 - c) * k >> 8) for c in rgb])


# ---- the colours -----------------------------------------------------------------------
colours = [WAITING] * COUNT  # the last ten, oldest first: rocket 0 is the oldest
colours_seen = -1
hot = 0  # goes up with each colour that is news


def colours_now(quiet):
    global colours_seen, hot
    try:
        FEED.update(quiet)
    except Exception as e:  # never let the network stop the countdown
        print(NAME + ":", repr(e))
    if FEED.serial != colours_seen:
        colours_seen = FEED.serial
        h = [c[0] for c in FEED.history[:COUNT]]
        if h:
            # fewer than ten known: those there are, round again
            for i in range(COUNT):
                colours[COUNT - 1 - i] = h[i % len(h)]
            if FEED.fresh:
                hot += 1


# ---- the shells: fireworks rendered in Blender (tools/shells3d.py), coloured here ---------
def load_shells():
    with open(HERE + "/shells.bin", "rb") as f:
        kinds, n = f.read(2)
        ms = [int.from_bytes(f.read(2), "little") for _ in range(kinds)]
        head = f.read(4 * (kinds * n + 1))
        starts = array("I", [int.from_bytes(head[i:i + 4], "little") for i in range(0, len(head), 4)])
        data = bytearray(starts[-1])
        mv = memoryview(data)
        at = 0
        while at < len(data):
            k = f.readinto(mv[at:])
            if not k:
                raise OSError("shells.bin is cut short")
            at += k
    # when each frame gives way to the next: close together at first (shells3d.py's TIMES)
    until = [array("H", [int(length * ((i + 1.5) / n) ** 1.45) for i in range(n)]) for length in ms]
    return n, starts, data, until


FRAMES, STARTS, SHELLS, UNTIL = load_shells()
KINDS = len(UNTIL)
# those burning: [inks, kind or -1, ms so far, x, y, mirrored, frame]
flames = [[array("i", [0] * 256), -1, 0, 0, 0, 0, 0] for _ in range(10)]
flames_at = 0


def burn(fb, dt):
    for f in flames:
        kind = f[1]
        if kind < 0:
            continue
        until = UNTIL[kind]
        n = f[6] if f[2] else 0
        while n < FRAMES and until[n] <= f[2]:
            n += 1
        if n == FRAMES:
            f[1] = -1
            continue
        f[6] = n
        f[2] += dt
        n += kind * FRAMES
        K.shell(fb, SKY, SHELLS, STARTS[n], STARTS[n + 1], f[3], f[4], f[5], f[0])


def no_fire():
    rockets[:] = []
    for f in flames:
        f[1] = -1


# ---- sparks and rockets -----------------------------------------------------------------
NP = 420
PX = array("i", [0] * NP)  # position, 1/256 px
PY = array("i", [0] * NP)
VX = array("i", [0] * NP)  # speed, 1/256 px a second
VY = array("i", [0] * NP)
LIFE = array("i", [0] * NP)  # ms left
PW = array("i", [0] * NP)  # colour
TRIG = array("i", [int(256 * math.cos(i * math.pi / 128)) for i in range(256)])
slot = 0
flash = 0.0
flash_rgb = WAITING
rockets = []  # [x, y, speed, burst height, colour, a big one drawn as a rocket, kind]


def spark(x, y, vx, vy, life, w):
    global slot
    k = slot
    slot = (k + 1) % NP
    PX[k], PY[k], VX[k], VY[k], LIFE[k], PW[k] = x, y, vx, vy, life, w


def light_up(rgb, k):
    global flash, flash_rgb
    flash = k
    flash_rgb = rgb


def shock(n, speed, cols):
    # sparks thrown out from the ring all round
    ws = [word(lighten(c, 50)) & 0xFFFFFF for c in cols]
    for j in range(n):
        a = j * 256 // n
        c, s = TRIG[a], TRIG[(a + 192) & 255]
        v = speed * (70 + random.randrange(60)) // 100
        spark(64 * 256 + c * 48, 52 * 256 + s * 48, c * v, s * v, 450 + random.randrange(450), ws[j * len(ws) // n])


def launch(x, rgb, top, big=False, kind=None):
    if kind is None:
        kind = random.randrange(KINDS)
    v = math.sqrt(2 * 40 * (110 - top) + 900)  # just enough to reach top still climbing
    rockets.append([x * 256.0, (ROCKET_Y if big else 118) * 256.0, -v * 256, top * 256, rgb, big, kind])


def burst(x, y, rgb, kind):
    # one of Blender's shells, its middle or its ring in the next of the ten colours
    global flames_at
    f = flames[flames_at]
    flames_at = (flames_at + 1) % len(flames)
    i = colours.index(rgb) if rgb in colours else 0
    for k in range(1, COUNT):
        other = colours[(i + k) % COUNT]
        if other != rgb:
            break
    K.inks(f[0], rgb[0], rgb[1], rgb[2], other[0], other[1], other[2])
    f[1], f[2], f[3], f[4], f[5] = kind, 0, (x >> 8) - 48, (y >> 8) - 40, random.randrange(2)
    light_up(rgb, 1.0)


def fly(fb, dt):
    s = dt / 1000.0
    for r in rockets[:]:
        r[1] += r[2] * s
        r[2] += 40 * 256 * s
        x, y = int(r[0]), int(r[1])
        for _ in range(3 if r[5] else 1):
            spark(x, y + (ROCKET_H * 256 if r[5] else 0), random.randrange(-1100, 1100), random.randrange(1500, 6000),
                  140 + random.randrange(220), 0x5090E0)
        if y <= r[3] or r[2] > -12 * 256:
            rockets.remove(r)
            burst(x, y, r[4], r[6])


def sky(fb, dt, glow_rgb, glow):
    # the city, the sparks, and the sky lit by a burst or by the count
    global flash
    K.sparks(WORK, NP, PX, PY, VX, VY, LIFE, PW, dt)
    flash = max(0.0, flash - dt * 0.003)
    f = flash * 0.17
    K.show(fb, BG, WORK, SKY, int(256 * math.exp(-dt / 85.0)),
           int(flash_rgb[0] * f + glow_rgb[0] * glow), int(flash_rgb[1] * f + glow_rgb[1] * glow),
           int(flash_rgb[2] * f + glow_rgb[2] * glow))
    burn(fb, dt)
    for r in rockets:
        if r[5]:
            c = r[4]
            x, y = int(r[0]) >> 8, int(r[1]) >> 8
            K.glow(fb, GLOW8, 17, x, y + ROCKET_H, 255, 170, 70)
            K.paint(fb, ROCKET, ROCKET_W, ROCKET_H, x - 3, y, c[0], c[1], c[2])


def standing(fb, first, lit):
    # the rockets still on the ground, from the one numbered first; those before lit are
    # burning at the fuse
    for i in range(first, COUNT):
        c = colours[i]
        x = rocket_x(i)
        K.glow(fb, GLOW8, 17, x, ROCKET_Y + 7, c[0] * 90 >> 8, c[1] * 90 >> 8, c[2] * 90 >> 8)
        K.paint(fb, ROCKET, ROCKET_W, ROCKET_H, x - 3, ROCKET_Y, c[0], c[1], c[2])
        if i < lit:
            k = 170 + random.randrange(86)
            K.glow(fb, GLOW8, 17, x, ROCKET_Y + 16, k, k * 170 >> 8, k * 70 >> 8)
            K.glow(fb, GLOW2, 5, x + random.randrange(-1, 2), ROCKET_Y + 14 + random.randrange(3), 255, 230, 160)


# ---- neon and words --------------------------------------------------------------------
def digit(fb, n, x, y, scale):
    K.neon(fb, SDF, n * 2240, x, y, scale, LUT, HIDE)


def number(fb, n, y, scale, rgb):
    # n in neon in the middle, its tubes 36 px tall at scale 256
    K.tint(LUT, CORE, HALO, rgb[0], rgb[1], rgb[2])
    text = str(n)
    step = 29 * scale
    x = 64 * 256 - step * (len(text) - 1) // 2
    for ch in text:
        digit(fb, ord(ch) - 48, x, y * 256, scale)
        x += step


def clock_face(fb, left, y, rgb):
    K.tint(LUT, CORE, HALO, rgb[0], rgb[1], rgb[2])
    h, m, s = left // 3600, left // 60 % 60, left % 60
    # HH:MM:SS, or M:SS in the last hour
    if h:
        scale, pairs = 132, ((h // 10, h % 10), (m // 10, m % 10), (s // 10, s % 10))
    else:
        scale, pairs = 215, ((m // 10, m % 10), (s // 10, s % 10))
    step = 28 * scale
    gap = 15 * scale
    x = 64 * 256 - (step * (2 * len(pairs) - 1) + gap * (len(pairs) - 1)) // 2
    r = 2 if h else 3
    for i, pair in enumerate(pairs):
        if i:
            cx = (x - step + (step + gap) // 2) >> 8
            for dy in (-7 * scale, 7 * scale):
                yy = y + (dy >> 8)
                for a in range(-r + 1, r):
                    for b in range(-r + 1, r):
                        if abs(a) + abs(b) < r:
                            pixel(fb, cx + a, yy + b, rgb)
            x += gap
        for n in pair:
            digit(fb, n, x, y * 256, scale)
            x += step


def pixel(fb, x, y, rgb):
    i = (y * 128 + x) * 4
    c = lighten(rgb, 110)
    fb[i], fb[i + 1], fb[i + 2] = c[0], c[1], c[2]


def words(fb, text, y, s, rgb, k=256):
    w = FONT.width(text, s)
    FONT.draw(K, fb, text, (129 - w) // 2, y, s, word(rgb, k), -16777216)


# ---- the scenes ------------------------------------------------------------------------
second = None  # the last second counted
show_ms = 0  # into the fireworks
sent = 0  # of the ten
next_at = 0
turn = 0  # through the ten colours
hot_seen = 0
extra = []


def waiting(fb, dt, left, year):
    # more than a minute to go
    rgb = colours[-1]
    sky(fb, dt, rgb, 0.03)
    standing(fb, 0, 0)
    # all of it up in the sky, clear of the landmarks
    pale = (225, 225, 235)
    words(fb, "NEW YEAR " + str(year) + " IN", 4, 1, pale)
    if left >= 86400:
        days = -(-left // 86400)
        number(fb, days, 30, 200, rgb)
        words(fb, "DAY" if days == 1 else "DAYS", 48, 1, pale)
    else:
        clock_face(fb, left, 32, rgb)


def counting(fb, dt, ms):
    # the last minute: ms to go, 1 to 59999
    global second
    n = (ms + 999) // 1000
    into = n * 1000 - ms  # ms into this second
    newest = colours[-1]
    rgb = colours[COUNT - n] if n <= COUNT else newest
    if n != second:
        second = n
        if n in (30, 20, 10):
            # each step is bigger, with more of the colours in it
            cols = [newest] if n == 30 else colours[5:] if n == 20 else colours
            shock({30: 60, 20: 90, 10: 130}[n], {30: 26, 20: 36, 10: 46}[n], cols)
            light_up(newest, {30: 0.8, 20: 1.1, 10: 1.5}[n])
        elif n <= 5:
            shock(70 + (5 - n) * 14, 44 + (5 - n) * 5, (rgb,))
            light_up(rgb, 1.3 + (5 - n) * 0.15)
        elif n < 10:
            light_up(rgb, 0.8)
        elif n < 20:
            light_up(newest, 0.35)
    ramp = 0.02 if n > 30 else 0.03 + (30 - n) * 0.004
    fly(fb, dt)
    sky(fb, dt, rgb, ramp)
    standing(fb, 0, COUNT + 1 - n)  # at 10 the first is lit, at 1 the last
    if n > 30:
        size, kick = 256, 0
    elif n > 20:
        size, kick = 290, 40
    elif n > 10:
        size, kick = 318, 55
    elif n > 5:
        size, kick = 340, 90
    else:
        size, kick = 410, 190
    if n == 10:
        size = 325
    if n in (30, 20):
        kick = 130
    if n <= 30:
        # the ring: a tick a second, in the ten colours, the going one fading out
        for i in range(n):
            c = colours[i * COUNT // TICKS]
            k = 256 if i < n - 1 else 256 - into * 256 // 1000
            x, y = RING[i]
            K.glow(fb, GLOW2, 5, x, y, c[0] * k >> 8, c[1] * k >> 8, c[2] * k >> 8)
    if into < 350:
        p = 350 - into
        size += kick * p * p // 122500
    number(fb, n, 52, size, rgb)


def fireworks(fb, dt, year):
    # the ten rockets, then a show in their colours over the year
    global show_ms, sent, next_at, turn, hot_seen
    if show_ms == 0:
        light_up((255, 255, 255), 2.2)
        no_fire()
        extra[:] = []
        sent = 0
        next_at = 0
        hot_seen = hot
    show_ms += dt
    if sent < COUNT:
        if show_ms >= next_at:
            i = sent
            launch(rocket_x(i), colours[i], (34, 20, 42, 26, 14, 30, 18, 40, 24, 32)[i], True, (1, 0, 4, 2, 5, 6, 3)[i % 7])
            sent += 1
            next_at = show_ms + 230
            if sent == COUNT:
                next_at = show_ms + 2200
    elif hot != hot_seen:
        # a new colour during the party: a volley of its own
        hot_seen = hot
        extra[:] = [colours[-1]] * 4
        next_at = show_ms
    elif show_ms >= next_at:
        if extra:
            c = extra.pop()
        else:
            c = colours[turn % COUNT]
            turn += 1
        launch(14 + random.randrange(100), c, 14 + random.randrange(40))
        next_at = show_ms + (260 if extra else 420 + random.randrange(620))
    fly(fb, dt)
    sky(fb, dt, WAITING, 0.0)
    standing(fb, sent, COUNT)
    since = show_ms - 3300
    if since > 0:
        # the year comes on a digit at a time, its colours moving through the ten
        text = str(year)
        step = 29 * 225
        x = 64 * 256 - step * (len(text) - 1) // 2
        for i, ch in enumerate(text):
            t = since - i * 260
            if t > 0:
                c = colours[(i + show_ms // 1400) % COUNT]
                K.tint(LUT, CORE, HALO, c[0], c[1], c[2])
                p = max(0, 260 - t)
                digit(fb, ord(ch) - 48, x, 70 * 256, 225 + p * p // 500)
            x += step
        # then the words, a letter at a time
        n = max(0, since - 1100) // 80
        if n:
            words(fb, ("HAPPY"[:n] + "     ")[:5], 9, 2, (255, 240, 215))
        if n > 5:
            words(fb, ("NEW YEAR"[:n - 5] + "        ")[:8], 27, 2, (255, 240, 215))


# ---- time ------------------------------------------------------------------------------
tick = None
tick_at = 0
off = 0
eve = None  # local seconds of the next midnight of the year
year = 0  # and the year it brings


def local_ms(now):
    """Local seconds and the ms into this one, or None before the clock is set. Whole numbers
    only: the board's floats are single precision."""
    global tick, tick_at, off
    t = int(time.time())
    if t < CLOCK_SET:
        return None
    if t != tick:
        tick, tick_at = t, now
        try:
            off = timezones.utc_offset(t) * 60
        except Exception:
            off = 0
    return t + off, min(999, time.ticks_diff(now, tick_at))


def keep_turn(go=False):
    # stays on screen, or (go) moves on at once. The firmware, Pimoroni's and the custom one,
    # moves on when its main program's last_changed is older than the turn's length, so that
    # is brought up to now, or put long ago. On a firmware without it, turns go on as usual
    try:
        m = __import__("__main__")
        if hasattr(m, "last_changed") and hasattr(m, "start_transition"):
            m.last_changed = time.time() - (1000000 if go else 0)
    except Exception:
        pass


last = None
demo_at = 0
mode = None


def enter(new):
    # a different scene: the count and the show each start clean
    global mode, second, show_ms
    if new != mode:
        mode = new
        second = None
        show_ms = 0
        if new != "show":
            no_fire()


def update():
    global last, demo_at, eve, year, mode, second, show_ms
    now = time.ticks_ms()
    gap = BACK + 1 if last is None else time.ticks_diff(now, last)
    last = now
    back = not 0 <= gap <= BACK
    dt = 33 if back else max(1, min(gap, 100))
    if back:
        mode = None
        load_city()  # the time zone may have been changed
        demo_at = now
        no_fire()
        for k in range(NP):
            LIFE[k] = 0
        K.fill(WORK, 0)
    fb = memoryview(screen)

    at = local_ms(now)
    if at is not None and (eve is None or at[0] >= eve or eve - at[0] > 32000000):
        year = time.gmtime(at[0])[0] + 1
        eve = time.mktime((year, 1, 1, 0, 0, 0, 0, 0))

    if demo:
        t = time.ticks_diff(now, demo_at)
        ms = DEMO_FROM - t
        colours_now(ms > 31000 or ms < -3000 or not FEED.history)
        over = ms < -DEMO_SHOW
        keep_turn(over)  # the next plugin's turn when it's over; on its own, round again
        if over:
            demo_at = now
        if ms > 0:
            enter("count")
            counting(fb, dt, ms)
        else:
            enter("show")
            fireworks(fb, dt, year or 2027)
        return

    if at is None:
        colours_now(True)
        enter("wait")
        sky(fb, dt, colours[-1], 0.03)
        standing(fb, 0, 0)
        words(fb, "NEW YEAR", 30, 2, (225, 225, 235))
        words(fb, "WAITING FOR THE TIME", 56, 1, (150, 150, 165))
        return

    left = eve - at[0]
    since = at[0] - (eve - year_seconds(year - 1))  # into this year
    party = since < 86400
    if stay and (left <= STAY_BEFORE or since < STAY_AFTER):
        keep_turn()
    colours_now((left > 60 and (not party or since > 4)) or not FEED.history)
    if party:
        enter("show")
        fireworks(fb, dt, year - 1)
    elif left > 60:
        enter("wait")
        waiting(fb, dt, left, year)
    else:
        enter("count")
        counting(fb, dt, max(1, left * 1000 - at[1]))


def year_seconds(y):
    return 31622400 if y % 4 == 0 and (y % 100 or y % 400 == 0) else 31536000


# ---- the settings page -----------------------------------------------------------------
def process_config(form):
    # a switch that's off isn't posted at all
    out = {k: "on" if form.get(k) == "on" else "off" for k in ("stay", "demo")}
    out["city"] = form.get("city") if city_known(form.get("city")) else "auto"
    with open(HERE + "/config.json", "w") as f:
        json.dump(out, f)
