# Seaside's real day: where the sun is for the board's place and time, and how the scene is
# lit by it, from full day through the golden hour, sunset, twilight and night to dawn.
# Worked out every half a minute or so, never per frame. Single-precision floats are fine:
# the big numbers (days since 2000) are kept as whole numbers.
import math
import time

# for tools and board tests only, never a setting: (utc_seconds, lat, lng) to use instead
# of the clock and the board's place. The plugin notices a change at its next frame
FORCE = None

# a city for each of the firmware's time zones (timezones.ZONES), for the sun's times when
# the weather plugin hasn't been told where the board is
CITIES = {
    "american_samoa": (-14.28, -170.70),  # Pago Pago
    "hawaii": (21.31, -157.86),  # Honolulu
    "alaska": (61.22, -149.90),  # Anchorage
    "pacific": (34.05, -118.24),  # Los Angeles
    "arizona": (33.45, -112.07),  # Phoenix
    "mountain": (39.74, -104.99),  # Denver
    "mexico": (19.43, -99.13),  # Mexico City
    "central": (41.88, -87.63),  # Chicago
    "colombia": (4.71, -74.07),  # Bogota
    "cuba": (23.11, -82.37),  # Havana
    "eastern": (40.71, -74.01),  # New York
    "venezuela": (10.48, -66.90),  # Caracas
    "atlantic": (44.65, -63.57),  # Halifax
    "newfoundland": (47.56, -52.71),  # St John's
    "brazil": (-23.55, -46.63),  # Sao Paulo
    "cape_verde": (14.93, -23.51),  # Praia
    "azores": (37.74, -25.68),  # Ponta Delgada
    "utc": (51.48, 0.0),  # Greenwich
    "uk": (51.51, -0.13),  # London
    "west_africa": (6.52, 3.38),  # Lagos
    "central_europe": (52.52, 13.40),  # Berlin
    "eastern_europe": (37.98, 23.73),  # Athens
    "egypt": (30.04, 31.24),  # Cairo
    "south_africa": (-26.20, 28.05),  # Johannesburg
    "moscow": (55.76, 37.62),  # Moscow
    "iran": (35.69, 51.39),  # Tehran
    "gulf": (25.20, 55.27),  # Dubai
    "pakistan": (24.86, 67.01),  # Karachi
    "india": (28.61, 77.21),  # Delhi
    "nepal": (27.72, 85.32),  # Kathmandu
    "bangladesh": (23.81, 90.41),  # Dhaka
    "indochina": (13.76, 100.50),  # Bangkok
    "china": (39.90, 116.40),  # Beijing
    "japan": (35.68, 139.69),  # Tokyo
    "darwin": (-12.46, 130.84),  # Darwin
    "adelaide": (-34.93, 138.60),  # Adelaide
    "brisbane": (-27.47, 153.03),  # Brisbane
    "sydney": (-33.87, 151.21),  # Sydney
    "solomon": (-9.43, 159.95),  # Honiara
    "fiji": (-18.14, 178.44),  # Suva
    "nz": (-36.85, 174.76),  # Auckland
    "samoa_tonga": (-13.83, -171.76),  # Apia
    "line_islands": (1.87, -157.43),  # Kiritimati
}
SOUTH_RULES = ("australia", "nz")


def place(weather):
    # (lat, lng): the weather plugin's, else the time zone's city, else a guess from the
    # zone's offset, else somewhere on the meridian. A saved place that isn't two numbers,
    # latitude -90..90, is passed over: solar() would fail on it or give nonsense
    if weather:
        try:
            lat, lng = float(weather[0]), float(weather[1])
            if -90.0 <= lat <= 90.0 and -360.0 <= lng <= 360.0:
                return lat, lng
        except Exception:
            pass
    key = None
    try:
        import config
        key = config.time_zone
    except Exception:
        pass
    if key in CITIES:
        return CITIES[key]
    try:
        import timezones
        for row in timezones.ZONES:
            if row[0] == key:
                return (-45.0 if row[3] in SOUTH_RULES else 45.0, row[2] / 4.0)
    except Exception:
        pass
    return (45.0, 0.0)


def days(y, m, d):
    # days from 2000-01-01 to y-m-d, in whole numbers
    if m <= 2:
        y -= 1
        m += 9
    else:
        m -= 3
    era = y // 400
    yoe = y - era * 400
    doe = yoe * 365 + yoe // 4 - yoe // 100 + (153 * m + 2) // 5 + d - 1
    return era * 146097 + doe - 730425


def solar(t, lat, lng):
    # the sun's elevation (degrees) and hour angle (radians, -pi..pi, 0 at local noon)
    # at t, seconds since the epoch in utc, and the moon's age (0..1, 0 new, 0.5 full).
    # t is a whole number, as time.time() gives (the board's gmtime() refuses a float).
    # The elevation is the sun's centre without refraction: the almanac's sunrise and
    # sunset are at -0.833. Within 0.02 degrees of the real sun from 2026 to 2035, on the
    # board too; the age is the mean moon's, within a day of the real one's
    g = time.gmtime(t)
    dd = days(g[0], g[1], g[2])  # whole days since 2000-01-01
    f = (g[3] * 3600 + g[4] * 60 + g[5]) / 86400 - 0.5  # and the fraction from noon
    rad = math.pi / 180
    mean = math.fmod(280.460 + 0.9856474 * dd + 0.9856474 * f, 360.0) * rad
    anom = math.fmod(357.528 + 0.9856003 * dd + 0.9856003 * f, 360.0) * rad
    lon = mean + (1.915 * math.sin(anom) + 0.020 * math.sin(2 * anom)) * rad
    eps = (23.439 - 0.0000004 * dd) * rad
    dec = math.asin(math.sin(eps) * math.sin(lon))
    ra = math.atan2(math.cos(eps) * math.sin(lon), math.cos(lon))
    gmst = math.fmod(280.46061837 + 0.98564736629 * dd + 360.98564736629 * f, 360.0)
    ha = math.fmod((gmst + lng) * rad - ra, 2 * math.pi)
    if ha > math.pi:
        ha -= 2 * math.pi
    elif ha < -math.pi:
        ha += 2 * math.pi
    la = lat * rad
    s = math.sin(la) * math.sin(dec) + math.cos(la) * math.cos(dec) * math.cos(ha)
    elev = math.asin(max(-1.0, min(1.0, s))) / rad
    age = math.fmod(dd - 5.26 + f, 29.530588) / 29.530588
    if age < 0:
        age += 1
    return elev, ha, age


def moon(t, lat, lng):
    # the moon seen from lat, lng at t (whole utc seconds, as solar()): (alt, ha, frac, waxing)
    #   alt     degrees: its centre's altitude from where the board is (parallax in, about a
    #           degree), without refraction, like solar()'s elevation. By the almanac it
    #           rises and sets (upper limb, 34' of refraction) at about -0.83, as the sun
    #           does: -0.57 less its radius, 0.25..0.28
    #   ha      radians, -pi..pi: its hour angle, 0 as it crosses the meridian, as solar()'s
    #   frac    how much of it is lit, 0..1, from the real angle between it and the sun
    #   waxing  True from new moon to full
    # The Astronomical Almanac's low-precision moon with Meeus's next largest terms. The
    # days are whole numbers and each mean motion's whole degrees a day are taken out as
    # integers, so the angles stay small and the board's floats are fine
    g = time.gmtime(t)
    dd = days(g[0], g[1], g[2])
    f = (g[3] * 3600 + g[4] * 60 + g[5]) / 86400 - 0.5
    rad = math.pi / 180
    sin = math.sin
    cos = math.cos
    fmod = math.fmod
    # mean longitude, elongation from the sun, the sun's anomaly, the moon's anomaly and
    # its argument of latitude (radians)
    lm = fmod(218.3164 + 13 * dd % 360 + 0.1763965 * dd + 13.1763965 * f, 360.0) * rad
    el = fmod(297.8502 + 12 * dd % 360 + 0.1907491 * dd + 12.1907491 * f, 360.0) * rad
    ms = fmod(357.5291 + dd % 360 - 0.0143997 * dd + 0.9856003 * f, 360.0) * rad
    mm = fmod(134.9634 + 13 * dd % 360 + 0.0649930 * dd + 13.0649930 * f, 360.0) * rad
    nf = fmod(93.2721 + 13 * dd % 360 + 0.2293502 * dd + 13.2293502 * f, 360.0) * rad
    e2 = 2 * el
    # its longitude past the mean, its latitude and its parallax (radians)
    dl = (6.2888 * sin(mm) + 1.2740 * sin(e2 - mm) + 0.6583 * sin(e2) + 0.2136 * sin(2 * mm)
          - 0.1851 * sin(ms) - 0.1143 * sin(2 * nf) + 0.0588 * sin(e2 - 2 * mm)
          + 0.0571 * sin(e2 - ms - mm) + 0.0533 * sin(e2 + mm) + 0.0458 * sin(e2 - ms)
          - 0.0409 * sin(ms - mm) - 0.0347 * sin(el) - 0.0304 * sin(ms + mm)) * rad
    bt = (5.1281 * sin(nf) + 0.2806 * sin(mm + nf) + 0.2777 * sin(mm - nf)
          + 0.1732 * sin(e2 - nf) + 0.0554 * sin(e2 - mm + nf) + 0.0463 * sin(e2 - mm - nf)
          + 0.0326 * sin(e2 + nf)) * rad
    par = (0.9508 + 0.0518 * cos(mm) + 0.0095 * cos(e2 - mm) + 0.0078 * cos(e2)
           + 0.0028 * cos(2 * mm)) * rad
    # the phase, from its longitude less the sun's (the sun's as solar() has it)
    ph = el + dl - (1.915 * sin(ms) + 0.020 * sin(2 * ms)) * rad
    cb = cos(bt)
    frac = 0.5 - 0.5 * cb * cos(ph)
    waxing = sin(ph) > 0
    # declination and right ascension, then the hour angle, as solar() has them
    lon = lm + dl
    eps = (23.439 - 0.0000004 * dd) * rad
    sb = sin(bt)
    se = sin(eps)
    ce = cos(eps)
    sn = sin(lon)
    sd = sb * ce + cb * se * sn
    ra = math.atan2(sn * ce * cb - sb * se, cos(lon) * cb)
    gmst = fmod(280.46061837 + 0.98564736629 * dd + 360.98564736629 * f, 360.0)
    h = (gmst + lng) * rad - ra
    # from the earth's centre to the board: the moon is 1 / sin(par) earth radii away;
    # x toward the meridian, y west, z north
    r = 1 / sin(par)
    cd = math.sqrt(max(0.0, 1 - sd * sd)) * r
    la = lat * rad
    cl = cos(la)
    sl = sin(la)
    x = cd * cos(h) - cl
    y = cd * sin(h)
    z = sd * r - sl
    s = (x * cl + z * sl) / math.sqrt(x * x + y * y + z * z)
    return math.asin(max(-1.0, min(1.0, s))) / rad, math.atan2(y, x), frac, waxing


# ------------------------------------------------------------------------- the light
# How the scene is lit, by the sun's elevation, as keys to blend between (smoothly, and the
# morning's with the evening's by the time of day, so nothing ever jumps). Each key: the
# elevation e, then
#   skyw  how much of the sky is this key's own (zenith, a band low down, the horizon) and
#         not the scene's day sky
#   lit, amb  light on the sand, foam, land and birds: times each channel, plus a little
#   sea   light on the sea's own colour; refl and reflw what its ripples catch
#   foam  the foam's colour
#   sunr  the sun's size, core its disc, gc its glare, a1 a2 w1 how strong and wide
#   pk    how strong its path on the water, pb pc the path's base and core, pw ph its
#         width and the core's length
#   glit0-2, glow  the path's glitter and glow; gts glc the wet sand's sheen and glints
#   cg, cgw  the clouds' glow; stars, moon how much they show
# The night keys are moonlit; light() darkens them when the moon is low, thin or set.
E, SKYW, ZEN, BAND, HOR, LIT, AMB, SEA, REFL, REFLW, FOAM, SUNR, CORE, GC, A1, A2, W1, PK, \
    PB, PC, PW, PH, GLIT0, GLIT1, GLIT2, GLOW, GTS, GLC, CG, CGW, STARS, MOON = range(32)

# the day itself, exactly as the midday scenes have it
DAY_KEY = (
    14.0, 0.0, (40, 92, 178), (160, 180, 205), (255, 204, 146),
    (1.0, 1.0, 1.0), (0.0, 0.0, 0.0), (1.0, 1.0, 1.0), (200, 200, 200), 0.0,
    (242, 248, 244), 1.0, (255, 255, 236), (255, 238, 196), 1.0, 1.0, 1.0,
    1.0, 0.3, 0.7, 1.0, 1.0,
    (255, 226, 160), (255, 244, 206), (255, 255, 250), (255, 242, 206), (3, 3, 2), (70, 66, 50),
    (255, 222, 184), 0.0, 0.0, 0.0,
)

NAMES = ("e", "skyw", "zen", "band", "hor", "lit", "amb", "sea", "refl", "reflw", "foam", "sunr",
         "core", "gc", "a1", "a2", "w1", "pk", "pb", "pc", "pw", "ph", "glit0", "glit1", "glit2",
         "glow", "gts", "glc", "cg", "cgw", "stars", "moon")


def key(base, **kw):
    # a key like base, with some of its values changed
    v = list(base)
    for name, x in kw.items():
        v[NAMES.index(name)] = x
    return tuple(v)


# evening: warm and deep, gold and orange to red, rose and violet
D_GOLD = key(
    DAY_KEY, e=6.0, skyw=0.35, hor=(255, 198, 136), lit=(1.0, 0.84, 0.62), amb=(0, 0, 0),
    sea=(0.95, 0.9, 0.85), refl=(220, 190, 170), reflw=0.12, foam=(250, 234, 206), sunr=1.15,
    core=(255, 236, 176), gc=(255, 188, 110), a1=1.0, a2=0.5, w1=1.15, pb=0.35, pc=0.65,
    pw=0.8, ph=0.85, glit0=(255, 196, 110), glit1=(255, 222, 160), glit2=(255, 244, 214),
    glow=(255, 208, 140), gts=(3, 2.5, 1.3), glc=(80, 60, 32), cg=(255, 214, 170), cgw=0.3)
D_LOW = key(
    D_GOLD, e=1.5, skyw=0.75, zen=(52, 84, 150), band=(200, 160, 150), hor=(255, 168, 86),
    lit=(0.95, 0.72, 0.52), amb=(6, 2, 10), sea=(0.7, 0.6, 0.64), refl=(205, 155, 145),
    reflw=0.35, foam=(244, 204, 172), sunr=1.4, core=(255, 206, 120), gc=(255, 160, 80),
    a1=1.6, a2=0.6, w1=1.5, pk=1.15, pb=0.5, pc=0.5, pw=0.6, ph=0.65, glit0=(255, 150, 50),
    glit1=(255, 196, 100), glit2=(255, 232, 170), glow=(255, 160, 80), gts=(4, 2.4, 1),
    glc=(92, 52, 18), cg=(255, 170, 120), cgw=0.55)
D_SET = key(  # sunset by the clock: the sun half in the sea
    D_LOW, e=-0.8, skyw=0.95, zen=(46, 66, 128), band=(204, 136, 136), hor=(255, 132, 60),
    lit=(0.8, 0.58, 0.46), amb=(8, 4, 16), sea=(0.52, 0.44, 0.54), refl=(196, 128, 134),
    reflw=0.5, foam=(222, 172, 150), sunr=1.55, core=(255, 168, 80), gc=(255, 120, 50), a1=1.7,
    a2=0.35, w1=1.7, pk=1.1, pb=0.55, pc=0.45, pw=0.5, ph=0.6, glit0=(255, 120, 36),
    glit1=(255, 170, 70), glit2=(255, 220, 150), glow=(255, 128, 52), gts=(4, 1.8, 0.7),
    glc=(90, 40, 12), cg=(255, 128, 100), cgw=0.7)
D_GONE = key(  # the last of it gone: the afterglow
    D_SET, e=-3.2, skyw=1.0, zen=(34, 50, 106), band=(160, 104, 124), hor=(236, 116, 70),
    lit=(0.48, 0.38, 0.42), amb=(10, 6, 18), sea=(0.4, 0.35, 0.46), refl=(160, 104, 124),
    reflw=0.55, foam=(160, 136, 144), core=(255, 150, 80), gc=(250, 110, 60), a1=1.1, a2=0.0,
    w1=1.9, pk=0.0, glow=(240, 120, 60), gts=(2, 1.2, 0.8), glc=(50, 26, 14),
    cg=(240, 104, 104), cgw=0.72)
D_DUSK = key(
    D_GONE, e=-6.0, zen=(20, 30, 74), band=(86, 66, 110), hor=(180, 90, 80),
    lit=(0.28, 0.25, 0.32), amb=(8, 8, 20), sea=(0.28, 0.27, 0.38), refl=(100, 84, 124),
    reflw=0.6, foam=(104, 100, 120), gc=(210, 90, 70), a1=0.55, w1=2.0, gts=(1.5, 1, 1),
    glc=(30, 20, 16), cg=(150, 76, 96), cgw=0.6, stars=0.25, moon=0.4)
NAUTICAL = key(
    D_DUSK, e=-9.5, zen=(9, 14, 42), band=(28, 32, 70), hor=(64, 52, 86), lit=(0.2, 0.2, 0.28),
    amb=(6, 8, 20), sea=(0.22, 0.23, 0.33), refl=(62, 70, 104), reflw=0.68, foam=(86, 94, 118),
    gc=(140, 64, 70), a1=0.12, gts=(1, 1, 1), glc=(20, 22, 30), cg=(58, 56, 82), cgw=0.72,
    stars=0.75, moon=0.9)
NIGHT = key(
    NAUTICAL, e=-14.0, zen=(5, 8, 26), band=(12, 18, 44), hor=(22, 30, 58),
    lit=(0.16, 0.18, 0.26), amb=(5, 8, 20), sea=(0.2, 0.22, 0.32), refl=(60, 74, 108),
    reflw=0.7, foam=(84, 96, 122), gc=(120, 60, 70), a1=0.0, cg=(46, 52, 76), cgw=0.8,
    stars=1.0, moon=1.0)
DUSK = (DAY_KEY, D_GOLD, D_LOW, D_SET, D_GONE, D_DUSK, NAUTICAL, NIGHT)

# morning: paler and cooler, lilac and pink to peach and gold
M_GOLD = key(
    D_GOLD, zen=(52, 104, 184), band=(172, 192, 214), hor=(255, 214, 162), lit=(1.0, 0.92, 0.8),
    sea=(0.95, 0.93, 0.92), refl=(220, 200, 190), foam=(250, 240, 222), sunr=1.12,
    core=(255, 242, 196), gc=(255, 204, 140), a1=1.0, a2=0.55, glit0=(255, 206, 130),
    glit1=(255, 228, 176), glit2=(255, 248, 226), glow=(255, 220, 160), gts=(3, 2.7, 1.6),
    glc=(78, 64, 40), cg=(255, 224, 190))
M_LOW = key(
    D_LOW, zen=(76, 112, 170), band=(220, 180, 172), hor=(255, 192, 128), lit=(0.95, 0.8, 0.66),
    amb=(6, 4, 12), sea=(0.74, 0.68, 0.74), refl=(214, 176, 174), foam=(246, 218, 200),
    sunr=1.35, core=(255, 222, 150), gc=(255, 182, 110), a1=1.5, a2=0.65, glit0=(255, 176, 90),
    glit1=(255, 212, 140), glit2=(255, 240, 200), glow=(255, 186, 116), gts=(4, 2.8, 1.4),
    glc=(90, 60, 30), cg=(255, 196, 168), cgw=0.5)
M_RISE = key(  # sunrise by the clock: the sun half out of the sea
    D_SET, zen=(64, 92, 150), band=(222, 160, 164), hor=(255, 164, 100), lit=(0.84, 0.66, 0.58),
    amb=(10, 6, 18), sea=(0.58, 0.52, 0.62), refl=(210, 150, 160), foam=(230, 190, 180),
    sunr=1.5, core=(255, 192, 110), gc=(255, 146, 86), glit0=(255, 150, 64),
    glit1=(255, 192, 110), glit2=(255, 230, 176), glow=(255, 150, 90), gts=(4, 2.2, 1.1),
    glc=(88, 48, 24), cg=(255, 160, 150), cgw=0.65)
M_FIRST = key(
    D_GONE, zen=(44, 62, 120), band=(180, 128, 152), hor=(244, 150, 108), lit=(0.52, 0.44, 0.5),
    amb=(10, 8, 20), sea=(0.44, 0.4, 0.52), refl=(176, 126, 150), foam=(170, 152, 164),
    sunr=1.5, core=(255, 192, 110), gc=(250, 136, 100), glow=(240, 150, 100),
    gts=(2, 1.4, 1), glc=(50, 32, 22), cg=(246, 140, 150))
M_DAWN = key(
    D_DUSK, zen=(24, 36, 84), band=(98, 82, 130), hor=(190, 116, 112), lit=(0.3, 0.27, 0.36),
    amb=(8, 8, 22), sea=(0.29, 0.28, 0.4), refl=(108, 92, 136), foam=(108, 104, 126),
    sunr=1.5, core=(255, 192, 110), gc=(210, 110, 104), cg=(160, 96, 126))
DAWN = (DAY_KEY, M_GOLD, M_LOW, M_RISE, M_FIRST, M_DAWN, NAUTICAL, NIGHT)

def smooth(t):
    return t * t * (3 - 2 * t)


def mixv(a, b, t):
    # two keys' values, or two colours, or two numbers, t of the way from a to b
    if isinstance(a, tuple):
        return tuple(mixv(a[i], b[i], t) for i in range(len(a)))
    return a + (b - a) * t


def at(keys, e):
    # the light at elevation e from one table
    if e >= keys[0][0]:
        return keys[0]
    for i in range(1, len(keys)):
        k = keys[i]
        if e >= k[0]:
            p = keys[i - 1]
            return mixv(p, k, smooth((p[0] - e) / (p[0] - k[0])))
    return keys[-1]


def darker(v, d):
    # the night's light with less moonlight: the keys' night is moonlit, and d (0..1) of
    # that light is gone. the stars come out brighter
    return key(v, lit=mixv(v[LIT], (0, 0, 0), 0.4 * d), amb=mixv(v[AMB], (0, 0, 0), 0.3 * d),
               sea=mixv(v[SEA], (0, 0, 0), 0.4 * d), refl=mixv(v[REFL], (0, 0, 0), 0.45 * d),
               foam=mixv(v[FOAM], (0, 0, 0), 0.45 * d), cg=mixv(v[CG], (0, 0, 0), 0.35 * d),
               stars=v[STARS] * (1 + 0.4 * d))


class Light:
    # real: from the clock (else the midday look, the sun where the scene put it).
    # e, sxf: the sun's elevation and how far across (-1 east .. 1 west as seen); me, mxf
    # the moon's, frac how much of it is lit, waxing which way, glow how much light it
    # gives (its phase and height). day: exactly the midday look
    def __init__(self, v, real=False, e=90.0, sxf=0.0, me=-90.0, mxf=0.0, frac=0.0, waxing=True,
                 south=False, wd=0.5, glow=0.0):
        self.v = v
        self.real = real
        self.e = e
        self.sxf = sxf
        self.me = me
        self.mxf = mxf
        self.frac = frac
        self.waxing = waxing
        self.south = south
        self.wd = wd
        self.glow = glow
        self.day = v is DAY_KEY


DAY = Light(DAY_KEY)


def light(t, lat, lng):
    # the light at t (utc seconds) at lat, lng, or None if the clock isn't set yet
    if time.gmtime(t)[0] < 2024:
        return None
    e, ha, _ = solar(t, lat, lng)
    me, mha, frac, waxing = moon(t, lat, lng)
    south = lat < 0
    hemi = -1.0 if south else 1.0
    s = math.sin(ha)
    wd = 0.5 + 0.5 * s  # 0 at six in the morning, 1 at six in the evening
    if e >= DAY_KEY[0]:
        v = DAY_KEY
    else:
        a = at(DAWN, e)
        b = at(DUSK, e)
        v = mixv(a, b, wd)
    # moonlight: a full moon well up gives the keys' night, a low or thin one less, none
    # (set, or new) a darker night with brighter stars
    h = (me + 1.5) / 10
    glow = frac * (0.0 if h < 0 else 1.0 if h > 1 else h)
    if v[STARS] > 0:
        v = darker(v, v[STARS] * (1 - glow))
    # facing the sea toward the equator: the sun and the moon come up on the left (north)
    # or the right (south) and go down on the other side
    return Light(v, True, e, s * hemi * 0.92, me, math.sin(mha) * hemi * 0.92, frac, waxing,
                 south, wd, glow)
