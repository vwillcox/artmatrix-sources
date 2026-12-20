# Advent Calendar: a traditional advent calendar for the 128 x 128 Art Matrix. A snowy village
# at night with 25 little doors; the doors of the days gone by are open, a tiny picture in each,
# and today's door glows. Each time the calendar comes on screen it zooms in on today's door,
# the door swings open and that day's short film plays full screen, then it zooms back out.
#
# The picture, the films and the thumbnails are on the SD card in /sd/advent_calendar (made by
# tools/, see tools/FILMS.md). The card is slow, so everything is read a little each frame;
# whatever is missing, the calendar carries on without it.
import gc
import math
import time

import timezones
from plugin_config import plugin_config


def _mod(name):
    return __import__(__name__ + "/" + name)


K = _mod("kern")
L = _mod("layout")
F = _mod("font")
S = _mod("store")

cfg = plugin_config("advent_calendar", {
    "films": "today",  # today: today's film each time; tour: today's, then the earlier days in turn
    "hour": "6",  # the hour (local) each day's door opens
    "cheerlights": "",  # "on": the fairy lights and today's door in the CheerLights colour
    "test": "",  # "on": pretend it's the date and time in pretend
    "pretend": "",  # as 2026-12-13T09:00
})


def _on(v):
    return v is True or v in ("on", "true", "1")


films_choice = "tour" if cfg["films"] == "tour" else "today"
try:
    open_hour = min(max(int(cfg["hour"]), 0), 23)
except (ValueError, TypeError):
    open_hour = 6
cheer_on = _on(cfg["cheerlights"])
test_on = _on(cfg["test"])
pretend = cfg["pretend"] if isinstance(cfg["pretend"], str) else ""
FEED = _mod("feed").get() if cheer_on else None
films_found = S.films_found

# ---- the date ------------------------------------------------------------------------

CLOCK_SET = 1735689600  # 2025-01-01: a board clock before this hasn't been set yet


def offset(now):
    # seconds local time is ahead of UTC. Whole numbers only: the board's floats are single
    # precision, and utc_offset and gmtime refuse them anyway
    try:
        return timezones.utc_offset(int(now)) * 60
    except Exception:
        return 0


def pretend_start(text):
    """UTC for a local date and time written as 2026-12-13T09:00, or None if it isn't one."""
    try:
        day, _, clock_time = text.partition("T")
        year, month, date = [int(p) for p in day.split("-")]
        hour, minute = [int(p) for p in clock_time.split(":")[:2]]
        if not (2000 <= year <= 2099 and 1 <= month <= 12 and 1 <= date <= 31 and 0 <= hour <= 23 and 0 <= minute <= 59):
            return None
        local = time.mktime((year, month, date, hour, minute, 0, 0, 0))
        return local - offset(local)
    except (ValueError, TypeError, OverflowError):
        return None


pretend_from = pretend_start(pretend) if test_on else None
testing = pretend_from is not None
started = time.ticks_ms()


def clock():
    if pretend_from is not None:
        return pretend_from + time.ticks_diff(time.ticks_ms(), started) // 1000
    return int(time.time())


def season():
    """(door, opened): door is today's, 1 to 25, in December up to Christmas Day; 26 from
    Boxing Day to 5 January, when every door is open; 0 the rest of the year. opened: today's
    door's hour has come."""
    now = clock()
    if now < CLOCK_SET:
        return 0, False
    t = time.gmtime(now + offset(now))
    month, date, hour = t[1], t[2], t[3]
    if month == 12 and date <= 25:
        return date, hour >= open_hour
    if month == 12 or (month == 1 and date <= 5):
        return 26, True
    return 0, False


def status():
    # a line for the settings page
    door, opened = season()
    if door == 0:
        return "Out of season: the calendar waits, closed, until 1 December"
    if door == 26:
        return "Christmas is here: every door is open and the films take turns"
    if opened:
        return "Door %d is open today" % door
    return "Door %d opens at %02d:00" % (door, open_hour)


# ---- colours ----------------------------------------------------------------------------


def word(r, g, b):
    return (r | (g << 8) | (b << 16)) - 16777216


NUMBER = word(255, 240, 205)
GOLD_NUMBER = word(255, 200, 70)
NUMBER_SHADOW = word(12, 10, 28)
LIFT = color.rgb(255, 255, 255, 20)
EDGE_LIGHT = color.rgb(255, 240, 200, 110)
EDGE_DARK = color.rgb(0, 0, 12, 150)
GOLD_EDGE = color.rgb(255, 196, 64, 230)
HOLE = color.rgb(8, 7, 16)
HOLE_SHADE = color.rgb(0, 0, 0, 140)
CARD = color.rgb(226, 214, 186)
CARD_SHADE = color.rgb(90, 70, 50, 110)
CARD_EDGE = color.rgb(255, 250, 235)
FLAP_SHADOW = color.rgb(0, 0, 0, 90)
BAND = color.rgb(4, 6, 14, 170)
WIRE = color.rgb(14, 44, 24)
WARM = (255, 190, 60)  # today's glow, unless the CheerLights colour is asked for
FAIRY = ((255, 40, 30), (255, 190, 40), (40, 230, 60), (60, 120, 255))

# ---- drawing the calendar ------------------------------------------------------------------


def number(img, n, x, y, size, gold=False):
    text = str(n)
    F.draw(K, memoryview(img), text, x + (size - F.width(text)) // 2, y + (size - 7) // 2, 1,
           GOLD_NUMBER if gold or n == 25 else NUMBER, NUMBER_SHADOW)


def closed_door(img, n):
    x, y = L.door(n)
    s = L.SIZE
    img.pen = LIFT
    img.rectangle(x, y, s, s)
    img.pen = EDGE_LIGHT
    img.rectangle(x, y, s, 1)
    img.rectangle(x, y + 1, 1, s - 1)
    img.pen = EDGE_DARK
    img.rectangle(x + 1, y + s - 1, s - 1, 1)
    img.rectangle(x + s - 1, y + 1, 1, s - 2)
    if n == 25:
        img.pen = GOLD_EDGE
        img.rectangle(x - 1, y - 1, s + 2, 1)
        img.rectangle(x - 1, y + s, s + 2, 1)
        img.rectangle(x - 1, y, 1, s)
        img.rectangle(x + s, y, 1, s)
    number(img, n, x, y, s)


def hole(img, n, thumb):
    x, y = L.door(n)
    s = L.SIZE
    img.pen = HOLE
    img.rectangle(x, y, s, s)
    if thumb is not None:
        img.blit(thumb, x + 1, y + 1)
    else:
        # no picture for that day: its number glows in the hole instead
        img.pen = color.rgb(255, 170, 50, 50)
        img.rectangle(x + 3, y + 3, s - 6, s - 6)
        number(img, n, x, y, s, True)
    img.pen = HOLE_SHADE
    img.rectangle(x + 1, y + 1, s - 2, 1)
    img.rectangle(x + 1, y + 2, 1, s - 3)


FLAP = 7  # how far the open flap reaches out to the left of its hinge
BULGE = 2  # and how much taller its far edge looks, being nearer


def flap(img, n):
    # the door swung open on its left hinge: the back of the card, seen at an angle
    x, y = L.door(n)
    s = L.SIZE
    img.pen = FLAP_SHADOW
    img.shape(shape.custom([vec2(x, y + 1), vec2(x, y + s + 1), vec2(x - FLAP + 1, y + s + BULGE + 1),
                            vec2(x - FLAP + 1, y - BULGE + 1)]))
    img.pen = CARD
    img.shape(shape.custom([vec2(x, y), vec2(x, y + s), vec2(x - FLAP, y + s + BULGE), vec2(x - FLAP, y - BULGE)]))
    img.pen = CARD_SHADE
    img.shape(shape.custom([vec2(x, y), vec2(x, y + s), vec2(x - 2, y + s + 1), vec2(x - 2, y - 1)]))
    img.pen = CARD_EDGE
    img.rectangle(x - FLAP, y - BULGE, 1, s + 2 * BULGE)


def open_door(img, n):
    hole(img, n, S.thumbs.get(n))
    flap(img, n)


def backdrop(img):
    # the picture if the card hasn't one: a night sky over snow
    for y in range(128):
        if y < 92:
            k = y * 256 // 92
            img.pen = color.rgb(6 + (24 * k >> 8), 10 + (40 * k >> 8), 34 + (80 * k >> 8))
        else:
            k = (y - 92) * 256 // 36
            img.pen = color.rgb(200 - (50 * k >> 8), 212 - (40 * k >> 8), 240 - (30 * k >> 8))
        img.rectangle(0, y, 128, 1)
    img.pen = color.rgb(255, 255, 240, 200)
    seed = 7
    for _ in range(40):
        seed = (seed * 25173 + 13849) & 65535
        img.rectangle(seed & 127, (seed >> 7) % 88, 1, 1)


def border(img):
    # a dark band round the edge, with the fairy lights' wire along it
    img.pen = BAND
    img.rectangle(0, 0, 128, 5)
    img.rectangle(0, 123, 128, 5)
    img.rectangle(0, 5, 5, 118)
    img.rectangle(123, 5, 5, 118)
    img.pen = WIRE
    img.rectangle(0, 2, 128, 1)
    img.rectangle(0, 125, 128, 1)
    img.rectangle(2, 0, 1, 128)
    img.rectangle(125, 0, 1, 128)


def read_picture():
    # the calendar's picture, read once a boot (the store module keeps it), whole: it's
    # done during the import, not in a frame
    if S.pic_ok is not None:
        return
    S.pic_ok = False
    if S.have_card:
        try:
            with open(S.DIR + "/calendar.jpg", "rb") as f:
                n = f.readinto(S.art_mv)
            S.pic.load_into(S.art_mv[:n])
            S.pic_ok = True
        except Exception as e:
            print("advent_calendar: no calendar picture:", repr(e))
    if not S.pic_ok:
        backdrop(S.pic)


def thumb_from(reader):
    # a thumbnail file: "AVT1", width and height (16 bits each), then RGBA bytes
    b = S.small
    if reader.failed or reader.got < 8 or b[0:4] != b"AVT1":
        return None
    w = b[4] | (b[5] << 8)
    h = b[6] | (b[7] << 8)
    if w != L.THUMB or h != L.THUMB or reader.got < 8 + w * h * 4:
        return None
    img = image(w, h)
    memoryview(img)[:] = S.small_mv[8:8 + w * h * 4]
    return img


budget_us = 0  # how long the card may be read for this frame
piece = 1024  # and the most to read at once


def builder(upto):
    """Builds the calendar with doors 1 to upto open in S.work, a step a frame, then swaps it
    in. The thumbnails it reads are kept."""
    yield
    w = S.work
    memoryview(w)[:] = memoryview(S.pic)  # 7 ms: PSRAM to PSRAM
    yield
    border(w)
    for n in range(upto + 1, 26):
        closed_door(w, n)
        if n % 4 == 0:
            yield
    yield
    # the open doors' thumbnails, and today's, for when its door opens
    for n in range(1, max(upto, today if today <= 25 else 0) + 1):
        if n not in S.thumbs:
            S.thumbs[n] = None
            if S.have_card:
                S.reader.start("%s/day%02d.thm" % (S.DIR, n), S.small_mv)
                yield  # opening a file reads the card's folder: the reading itself comes next frame
                while not S.reader.step(budget_us, piece):
                    yield
                S.thumbs[n] = thumb_from(S.reader)
        if n <= upto:
            hole(w, n, S.thumbs[n])
            yield
    for n in range(1, upto + 1):
        flap(w, n)
        if n % 3 == 0:
            yield
    S.work = S.cal
    S.cal = w
    S.patch_at = None
    S.ready = True
    S.built_for = upto


# what the store doesn't have yet: the picture, and a calendar with every door closed to show
# until the real one is built
if not hasattr(S, "pic"):
    S.pic = image(128, 128)
    S.pic_ok = None
read_picture()
if not S.ready:
    memoryview(S.cal)[:] = memoryview(S.pic)
    border(S.cal)
    for _n in range(1, 26):
        closed_door(S.cal, _n)

# ---- the fairy lights, the glow and the snow ----------------------------------------------

_pos = []
for _x in range(4, 125, 8):
    _pos += (_x, 2)
for _y in range(12, 117, 8):
    _pos += (125, _y)
for _x in range(124, 3, -8):
    _pos += (_x, 125)
for _y in range(116, 11, -8):
    _pos += (2, _y)
BULBS = len(_pos) // 2
POS = __import__("array").array("i", _pos)
MPOS = __import__("array").array("i", _pos)  # where they are on a zoomed screen
del _pos
COLS = __import__("array").array("i", [0] * BULBS)
PH = bytearray(BULBS)
_seed = 11
for _i in range(BULBS):
    _seed = (_seed * 25173 + 13849) & 65535
    PH[_i] = _seed >> 10
TAB = bytearray(int(255 * (0.6 + 0.4 * math.sin(_i * math.pi / 32))) for _i in range(64))
SPR = bytearray(25)  # a bulb's light: a bright core and a little halo
for _i in range(25):
    _d = (_i % 5 - 2) ** 2 + (_i // 5 - 2) ** 2
    SPR[_i] = (255, 230, 150, 0, 70, 45, 0, 0, 22)[_d]
lit = None  # the colour the lights are now: None for the fairy colours


def light_colours(rgb):
    global lit
    lit = rgb
    for i in range(BULBS):
        r, g, b = rgb if rgb is not None else FAIRY[i % 4]
        COLS[i] = r | (g << 8) | (b << 16)


light_colours(None)

FLAKES = 36
FL = __import__("array").array("i", [0] * (FLAKES * 3))
RNG = __import__("array").array("i", [5])
for _i in range(FLAKES):
    _seed = (_seed * 25173 + 13849) & 65535
    FL[3 * _i] = (_seed >> 1)
    _seed = (_seed * 25173 + 13849) & 65535
    FL[3 * _i + 1] = _seed >> 1
    FL[3 * _i + 2] = 2 + (_seed & 3)


def glow_rgb():
    if FEED is not None and FEED.rgb is not None:
        return FEED.rgb
    return WARM


_pens = [None, None]


def glow_pens():
    # the glow's pens at 16 strengths, made once for each colour (fewer objects a frame, so
    # fewer pauses to collect them)
    rgb = glow_rgb()
    if _pens[0] != rgb:
        r, g, b = rgb
        _pens[0] = rgb
        _pens[1] = [[color.rgb(r, g, b, a * (3 + k) // 18) for k in range(16)] for a in (36, 140, 80, 45)]
    return _pens[1]


SPARK = [color.rgb(255, 255, 235, a) for a in range(0, 256, 16)]


def sparkle(img, x, y, a):
    img.pen = SPARK[a >> 4]
    img.rectangle(x, y, 1, 1)
    img.pen = SPARK[a >> 5]
    img.rectangle(x - 1, y, 1, 1)
    img.rectangle(x + 1, y, 1, 1)
    img.rectangle(x, y - 1, 1, 1)
    img.rectangle(x, y + 1, 1, 1)


def glow_door(img, n, t, sx=0, sy=0, k=1):
    """Today's door, closed: a pulsing glow round it, sparkles running round its edge. sx, sy
    and k place it on a zoomed screen: card x shows at (x - sx) * k."""
    x, y = L.door(n)
    s = L.SIZE
    pens = glow_pens()
    level = int(7.5 + 7.5 * math.sin(t * 0.004))
    th = max(1, int(k + 0.5))
    for d in (3, 2, 1):
        x0, y0 = int((x - d - sx) * k + 0.5), int((y - d - sy) * k + 0.5)
        w = int((x + s + d - sx) * k + 0.5) - x0
        img.pen = pens[d][level]
        img.rectangle(x0, y0, w, th)
        img.rectangle(x0, y0 + w - th, w, th)
        img.rectangle(x0, y0 + th, th, w - 2 * th)
        img.rectangle(x0 + w - th, y0 + th, th, w - 2 * th)
    x0, y0 = int((x - sx) * k + 0.5), int((y - sy) * k + 0.5)
    img.pen = pens[0][level]
    img.rectangle(x0, y0, int((x + s - sx) * k + 0.5) - x0, int((y + s - sy) * k + 0.5) - y0)
    if k != 1:
        return
    around = 4 * (s + 2)
    for k in (0, 1):
        u = (t // 30 + k * around // 2) % around
        side, along = u // (s + 2), u % (s + 2)
        if side == 0:
            px, py = x - 1 + along, y - 2
        elif side == 1:
            px, py = x + s + 1, y - 1 + along
        elif side == 2:
            px, py = x + s - along, y + s + 1
        else:
            px, py = x - 2, y + s - along
        sparkle(img, px, py, 150 + int(100 * math.sin(t * 0.01 + k * 3)))


def draw_calendar(t, dt):
    """The calendar as it stands, on the screen: the built picture, then what moves. (Drawn
    on the screen itself: the heap is slow PSRAM, where a copy takes 7 ms, not 1.75.)"""
    fb = memoryview(screen)
    fb[:] = memoryview(S.cal)
    if 1 <= today <= 25 and not open_now:
        glow_door(screen, today, t)
    K.bulbs(fb, POS, COLS, PH, BULBS, t // 45, SPR, TAB)
    if today == 0:
        K.flakes(fb, FL, FLAKES, dt, RNG)


def patch_open():
    # today's door, just opened, drawn into the calendar; what was there is kept, to put back
    # when the calendar comes round again and the door is shut once more
    x, y = L.door(today)
    x0, y0 = max(0, x - FLAP - 1), max(0, y - BULGE - 1)
    w, h = x + L.SIZE + 1 - x0, y + L.SIZE + BULGE + 2 - y0
    S.patch.blit(S.cal, rect(x0, y0, w, h), rect(0, 0, w, h))
    S.patch_at = (x0, y0, w, h)
    open_door(S.cal, today)


def unpatch():
    if S.patch_at is not None:
        x0, y0, w, h = S.patch_at
        S.cal.blit(S.patch, rect(0, 0, w, h), rect(x0, y0, w, h))
        S.patch_at = None


def test_mark():
    if testing:
        F.draw(K, memoryview(screen), "TEST", 1, 0, 1, GOLD_NUMBER, NUMBER_SHADOW)


# ---- zooming in on a door ---------------------------------------------------------------------


def ease(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def zoom_rect(n, e):
    """The square of the card on screen when zoomed in on door n by e (0 the whole card, 1
    right in): it zooms about a fixed point, so nothing slides."""
    x, y = L.door(n)
    k1 = L.ZOOM / 128
    k = k1 ** e
    half = (L.SIZE - L.ZOOM) / 2
    px = (x + half) / (1 - k1)
    py = (y + half) / (1 - k1)
    return px * (1 - k), py * (1 - k), 128 * k


def zoomed(e, t):
    """The calendar zoomed in on the door being shown by e: the built picture blown up, with
    the lights and today's glow drawn over it where they are now."""
    sx, sy, size = zoom_rect(show_door, e)
    sx, sy, size = int(sx + 0.5), int(sy + 0.5), int(size + 0.5)
    screen.blit(S.cal, rect(sx, sy, size, size), rect(0, 0, 128, 128))
    k = 128 / size
    for i in range(2 * BULBS):
        MPOS[i] = int((POS[i] - (sx if i & 1 == 0 else sy)) * k)
    K.bulbs(memoryview(screen), MPOS, COLS, PH, BULBS, t // 45, SPR, TAB)
    if 1 <= today <= 25 and not open_now:
        glow_door(screen, today, t, sx, sy, k)


def on_screen(n):
    # door n on screen when zoomed right in: x, y, size, and where its hole is
    x, y = L.door(n)
    k = 128 / L.ZOOM
    sx, sy, _ = zoom_rect(n, 1)
    dx, dy = int((x - sx) * k + 0.5), int((y - sy) * k + 0.5)
    ds = int(L.SIZE * k + 0.5)
    hk = int((L.SIZE - L.HOLE) / 2 * k + 0.5)
    return dx, dy, ds, dx + hk, dy + hk, ds - 2 * hk


def big_number(n, hx, hy, hs, t):
    # the door's number, large and glowing, for a day with no film
    r, g, b = glow_rgb()
    screen.pen = color.rgb(r, g, b, int(60 + 40 * math.sin(t * 0.005)))
    screen.rectangle(hx + hs // 6, hy + hs // 6, hs - hs // 3, hs - hs // 3)
    text = str(n)
    s = max(1, hs // 20)
    F.draw(K, memoryview(screen), text, hx + (hs - F.width(text, s)) // 2, hy + (hs - 7 * s) // 2, s,
           GOLD_NUMBER, NUMBER_SHADOW)


ANGLE = 1.93  # radians the door swings to: 110 degrees, as far as the drawn open flap
BACK = 0.36  # how far the open flap reaches, as part of the door's width: FLAP / SIZE


def swing(u, t):
    """The zoomed-in door swinging open by u (0 shut, 1 open): what's behind it in the hole,
    then the flap, squashed as it turns."""
    dx, dy, ds, hx, hy, hs = on_screen(show_door)
    screen.pen = HOLE
    screen.rectangle(dx, dy, ds, ds)
    if film_ok:
        screen.blit(S.still, rect(0, 0, 128, 128), rect(hx, hy, hs, hs))
    else:
        big_number(show_door, hx, hy, hs, t)
    a = ANGLE * ease(u)
    c = math.cos(a)
    b = int(BULGE * 128 / L.ZOOM * math.sin(a) / math.sin(ANGLE) + 0.5)
    if c > 0.02:
        x, y = L.door(show_door)
        w = int(ds * c + 0.5)
        screen.blit(S.cal, rect(x, y, L.SIZE, L.SIZE), rect(dx, dy - b, w, ds + 2 * b))
        screen.pen = color.rgb(0, 0, 0, int(150 * (1 - c)))
        screen.rectangle(dx, dy - b, w, ds + 2 * b)
    elif c < -0.02:
        w = int(ds * -c * BACK / -math.cos(ANGLE) + 0.5)
        screen.pen = CARD
        screen.rectangle(dx - w, dy - b, w, ds + 2 * b)
        screen.pen = CARD_SHADE
        screen.rectangle(dx - w // 3, dy - b, w // 3, ds + 2 * b)
        screen.pen = CARD_EDGE
        screen.rectangle(dx - w, dy - b, 1, ds + 2 * b)


def grow(e):
    # the film's picture between the hole (0) and the whole screen (1)
    _, _, _, hx, hy, hs = on_screen(show_door)
    x, y, s = int(hx * (1 - e) + 0.5), int(hy * (1 - e) + 0.5), int(hs + (128 - hs) * e + 0.5)
    screen.blit(S.still, rect(0, 0, 128, 128), rect(x, y, s, s))


# ---- the films ---------------------------------------------------------------------------------
# A film is tools/pack.py's .clip: "STC1", frames a second x100 and the number of frames (16 bits
# each), where each frame starts in the file (32 bits each, one more for the end), then the
# frames, each a 128 x 128 JPEG. It's read whole into S.film, as the file is laid out.

film_ok = False  # the film for show_door is (being) read and can play


def start_film(n):
    global film_ok
    film_ok = True
    if S.film_door == n and not S.film_failed:
        return  # still in memory from last time
    S.film_door = n
    S.film_failed = False
    S.film_frames = 0
    S.film_got = 0
    if not S.have_card:
        S.film_failed = True
    else:
        S.reader.start("%s/day%02d.clip" % (S.DIR, n), S.film_mv)
        S.reader.film = n
        if S.reader.failed:
            S.film_failed = True
    film_ok = not S.film_failed


def film_step(budget):
    """Reads more of the film, if it's being read."""
    global film_ok
    r = S.reader
    if r.done or getattr(r, "film", None) != S.film_door:
        return
    r.step(budget, piece)
    S.film_got = r.got
    if S.film_frames == 0 and r.got >= 8:
        b = S.film
        n = b[6] | (b[7] << 8)
        if b[0:4] != b"STC1" or n == 0:
            r.stop()
            r.done = True
            r.failed = True
        elif r.got >= 8 + 4 * (n + 1):
            starts = [b[8 + 4 * i] | (b[9 + 4 * i] << 8) | (b[10 + 4 * i] << 16) | (b[11 + 4 * i] << 24) for i in range(n + 1)]
            fit = n
            while fit and starts[fit] > S.FILM_MAX:
                fit -= 1  # too long for memory: what fits loops
            S.film_starts = starts
            S.film_fps = (b[4] | (b[5] << 8)) / 100 or 12
            S.film_frames = fit
            r.want = min(starts[fit], S.FILM_MAX)
            if fit == 0:
                r.failed = True
    if r.done and (r.failed or S.film_frames == 0):
        S.film_failed = True
        film_ok = False


def frame_ready(i):
    return S.film_frames and S.film_starts[i + 1] <= S.film_got


def decode(i, onto):
    a, b = S.film_starts[i], S.film_starts[i + 1]
    onto.load_into(S.film_mv[a:b])


# ---- the show --------------------------------------------------------------------------------

BACK_MS = 1500  # a gap in frames this long means it went off screen and has come back
HOLD_FIRST = 1300  # ms the calendar shows first (the firmware's fade takes 500 of them)
HOLD_BETWEEN = 3000  # and between one film and the next, on a long turn
ZOOM_MS = 1100
SWING_MS = 900
GROW_MS = 450
SHRINK_MS = 450
UNZOOM_MS = 950
NUMBER_MS = 2500  # how long a day with no film shows its number
WAIT_MS = 4000  # the longest to wait for a film to start arriving

HOLD, ZOOM, WAIT, SWING, GROW, FILM, SHRINK, UNZOOM, NUMBERED = range(9)

last = None
visit_at = 0
turn_end = 0
phase = HOLD
phase_at = 0  # ticks the phase began
hold_until = 0  # ms into the visit the hold ends
show_door = 0
swinging = False  # the show opens today's door
today, opened = 0, False
open_now = False  # today's door has been opened on this visit
building = None
season_at = None
shown = -1  # the film's frame on screen
film_start = 0
film_loops = 1
stalls = 0  # frames the film waited for the card (for tests)
shows = 0  # doors shown on this visit
tidy = False  # the next frame, a still one, collects the heap's garbage instead of drawing


def turn_ms():
    try:
        import config
        return max(int(config.delay), 3) * 1000
    except Exception:
        return 10000


def check_season():
    global today, opened, building, season_at
    season_at = time.ticks_ms()
    today, opened = season()
    upto = 25 if today == 26 else max(today - 1, 0)
    if building is None and S.built_for != upto:
        building = builder(upto)


def plan():
    """The next door to show, and whether it opens: (door, opens), or None."""
    if today == 0:
        return None
    if today == 26:
        return 1 + S.tour_at % 25, False
    latest = today if opened else today - 1
    if latest < 1:
        return None
    door = latest
    if films_choice == "tour":
        # today's, then 1, 2, ... up to yesterday's, then today's again
        k = S.tour_at % latest
        door = latest if k == 0 else k
    return door, door == today and opened and not open_now


def film_ms():
    if film_ok and S.film_frames:
        return int(S.film_frames * 1000 / S.film_fps)
    return NUMBER_MS


def show_needs():
    return ZOOM_MS + SWING_MS + GROW_MS + SHRINK_MS + UNZOOM_MS + film_ms()


def go(p, now):
    global phase, phase_at
    phase = p
    phase_at = now


def next_show(now):
    global show_door, swinging
    p = plan()
    if p is None:
        return False
    show_door, swinging = p
    if building is None:
        start_film(show_door)
    return True


def begin_visit(now):
    global visit_at, turn_end, hold_until, open_now, shows, tidy
    visit_at = now
    tidy = True
    turn_end = time.ticks_add(now, turn_ms() + 200)
    open_now = False
    shows = 0
    unpatch()
    check_season()
    go(HOLD, now)
    t = turn_ms()
    hold_until = HOLD_FIRST if t >= 9000 else 600
    next_show(now)
    if FEED is not None:
        FEED.ask()  # the first poll may stall a moment: now, while the fade holds the picture


def update():
    global last, building, phase, hold_until, open_now, shown, film_start, film_loops, budget_us, turn_end, piece, stalls, shows, tidy
    now = time.ticks_ms()
    back = last is None or time.ticks_diff(now, last) > BACK_MS
    dt = 30 if back else min(time.ticks_diff(now, last), 100)
    last = now
    if back:
        begin_visit(now)
    if time.ticks_diff(now, turn_end) > 0:
        # still on screen after the turn: the only plugin on, so the turns go on
        turn_end = time.ticks_add(now, turn_ms())
    vt = time.ticks_diff(now, visit_at)
    pt = time.ticks_diff(now, phase_at)
    if tidy and phase == HOLD and not back:
        # a collection (~5-15 ms) in a frame of its own while the calendar holds still (the
        # picture stays from the last frame), so the heap never fills during a show and a
        # collection never lands in the zoom, the swing or the film
        tidy = False
        gc.collect()
        return

    if FEED is not None:
        FEED.update()
        if FEED.rgb != lit and FEED.rgb is not None:
            light_colours(FEED.rgb)

    # the card: a piece a frame while the calendar holds still (the film plays as soon as its
    # first frame is in, and the rest streams in between its frames); nothing while zooming
    budget_us = 8000 if phase in (HOLD, WAIT, NUMBERED) else 0
    if phase == WAIT and film_ok and frame_ready(0):
        budget_us = 0  # this frame decodes the film's first frame (~20 ms): no reading as well
    piece = 2048 if phase == WAIT else 1024  # 1 kB: ~6 ms at 8 MHz, while the calendar's drawn too
    if budget_us:
        if building is not None:
            try:
                next(building)
            except StopIteration:
                building = None
                if show_door and phase == HOLD:
                    start_film(show_door)
        else:
            film_step(budget_us)

    if phase == HOLD:
        draw_calendar(vt, dt)
        if vt >= hold_until:
            if season_at is None or time.ticks_diff(now, season_at) > 1000:
                check_season()
            left = time.ticks_diff(turn_end, now)
            # the first door of a visit always opens, even on a turn too short to see it all
            if show_door and building is None and (not shows or left > show_needs()):
                go(ZOOM, now)
                shows += 1
                S.tour_at += 1  # the tour moves on once a door is really shown
            elif FEED is not None and vt > 30000:
                FEED.ask()
        elif FEED is not None and shows and FEED.rgb is not None:
            FEED.ask()  # holding still between films: a later read (only the first can stall)
    elif phase == ZOOM:
        zoomed(ease(pt / ZOOM_MS), vt)
        if pt >= ZOOM_MS:
            go(WAIT, now)
    elif phase == WAIT:
        # the film is read at the top of update(), a piece a frame. Once its first frame is in,
        # that's decoded in a frame of its own (~20 ms): the zoomed picture stays from the
        # frame before. (Reading, drawing and decoding in one frame took ~60 ms, early in the
        # swing.)
        if film_ok and frame_ready(0):
            decode(0, S.still)
            go(SWING if swinging else GROW, now)
        else:
            zoomed(1, vt)
            if not film_ok or pt > WAIT_MS:
                film_fail()
                go(SWING if swinging else NUMBERED, now)
    elif phase == SWING:
        zoomed(1, vt)
        swing(pt / SWING_MS, vt)
        if pt >= SWING_MS:
            opening()
            go(GROW if film_ok else NUMBERED, now)
    elif phase == NUMBERED:
        zoomed(1, vt)
        swing(1, vt)
        if pt >= NUMBER_MS:
            opening()
            go(UNZOOM, now)
    elif phase == GROW:
        zoomed(1, vt)
        if not open_now and swinging:
            swing(1, vt)
        grow(ease(pt / GROW_MS))
        if pt >= GROW_MS:
            opening()
            go(FILM, now)
            shown = 0
            film_start = now
            left = time.ticks_diff(turn_end, now) - SHRINK_MS - UNZOOM_MS - 400
            film_loops = max(1, min(3, left // max(film_ms(), 1)))
            memoryview(screen)[:] = memoryview(S.still)
            test_mark()
    elif phase == FILM:
        n = S.film_frames
        due = int(pt * S.film_fps / 1000)
        if due >= n * film_loops:
            decode(shown, S.still)
            go(SHRINK, now)
        else:
            i = due % n
            if i != shown and frame_ready(i):
                decode(i, screen)
                shown = i
                test_mark()
            elif i != shown:
                stalls += 1  # its next frame isn't read yet: the last one stays a moment longer
            else:
                piece = 2048
                film_step(8000)  # nothing to draw this frame: read more instead (2 kB, ~10 ms)
    elif phase == SHRINK:
        zoomed(1, vt)
        grow(1 - ease(pt / SHRINK_MS))
        if pt >= SHRINK_MS:
            go(UNZOOM, now)
    elif phase == UNZOOM:
        zoomed(1 - ease(pt / UNZOOM_MS), vt)
        if pt >= UNZOOM_MS:
            go(HOLD, now)
            hold_until = vt + HOLD_BETWEEN
            draw_calendar(vt, 0)
            tidy = True
            if not next_show(now):
                hold_until = 1 << 30
    if phase != FILM:
        test_mark()


def opening():
    # the show's door has swung open: today's stays open till the calendar next comes round
    global open_now
    if swinging and not open_now:
        open_now = True
        patch_open()


def film_fail():
    global film_ok
    film_ok = False
    S.film_failed = True
    S.reader.stop()
    S.reader.done = True
