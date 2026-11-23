"""Checks the sun maths at the top of seaside/sun.py (CITIES, place(), days(), solar()) on
this computer: against PyEphem and Astral, and in the board's own number format.

    uv run --no-project --with ephem --with astral --with timezonefinder python tools/test_sun.py
    ... tools/test_sun.py --cap     the reference lines for cap/sun_math.py (what the board
                                    should print for its cases, then the real sun)

Exits 1 if anything is off target: sunrise/sunset 2 minutes, elevation 0.5 degrees.

What the board is (pimoroni/micropython f5a71a6f, pinned in artmatrix/ci/micropython.sh):
  - rp2 port, MICROPY_EPOCH_IS_1970 (ports/rp2/mpconfigport.h): time.time() and
    time.mktime() count seconds from 1970-01-01 utc, as this computer does, so board seconds
    and Unix seconds are the same numbers. solar() goes through time.gmtime() anyway, so it
    follows whichever epoch the board has.
  - time.gmtime() takes an int from 0 to 2**32 - 1 (MICROPY_TIMESTAMP_IMPL_UINT); a float
    raises TypeError, a negative number OverflowError. time.time() is an int.
  - floats are single precision, and packed into the object word (MICROPY_OBJ_REPR_C in
    artmatrix/board/mpconfigboard.h): every float the code holds loses its two lowest
    mantissa bits, filled back from the next two when read (py/obj.h). So about 22 bits,
    not 24. "board" mode below runs solar() with every value rounded that way after every
    operation and every literal, and the math functions rounded to single precision.

The sunrise and sunset of solar() are where its elevation (geometric, the sun's centre, no
refraction) crosses -0.833 degrees: 34' of refraction plus 16' of the sun's radius, the
almanac's sunrise. PyEphem is asked the same question (centre, no refraction, horizon -0:50);
Astral uses the same convention.
"""
import ast
import calendar
import datetime as dt
import math
import operator
import os
import struct
import sys
import types
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SUN = os.path.join(ROOT, "seaside", "sun.py")
CAP = os.path.join(ROOT, "cap", "sun_math.py")
FIRMWARE = os.environ.get("ARTMATRIX", os.path.expanduser("~/Projects/artmatrix"))
TIMEZONES = os.path.join(FIRMWARE, "modules", "python", "timezones.py")

RISE = -0.8333  # degrees: the sun's centre at sunrise and sunset, geometric
RISE_MIN = 2.0  # targets: minutes, degrees
ELEV_DEG = 0.5

YEARS = range(2026, 2036)
DATES = [(y, m, d) for y in YEARS for (m, d) in ((3, 20), (6, 21), (9, 22), (12, 21))]

# the zones as the world has them, for the local time check
IANA = {
    "american_samoa": "Pacific/Pago_Pago", "hawaii": "Pacific/Honolulu",
    "alaska": "America/Anchorage", "pacific": "America/Los_Angeles",
    "arizona": "America/Phoenix", "mountain": "America/Denver",
    "mexico": "America/Mexico_City", "central": "America/Chicago",
    "colombia": "America/Bogota", "cuba": "America/Havana", "eastern": "America/New_York",
    "venezuela": "America/Caracas", "atlantic": "America/Halifax",
    "newfoundland": "America/St_Johns", "brazil": "America/Sao_Paulo",
    "cape_verde": "Atlantic/Cape_Verde", "azores": "Atlantic/Azores", "utc": "UTC",
    "uk": "Europe/London", "west_africa": "Africa/Lagos", "central_europe": "Europe/Berlin",
    "eastern_europe": "Europe/Athens", "egypt": "Africa/Cairo",
    "south_africa": "Africa/Johannesburg", "moscow": "Europe/Moscow", "iran": "Asia/Tehran",
    "gulf": "Asia/Dubai", "pakistan": "Asia/Karachi", "india": "Asia/Kolkata",
    "nepal": "Asia/Kathmandu", "bangladesh": "Asia/Dhaka", "indochina": "Asia/Bangkok",
    "china": "Asia/Shanghai", "japan": "Asia/Tokyo", "darwin": "Australia/Darwin",
    "adelaide": "Australia/Adelaide", "brisbane": "Australia/Brisbane",
    "sydney": "Australia/Sydney", "solomon": "Pacific/Guadalcanal", "fiji": "Pacific/Fiji",
    "nz": "Pacific/Auckland", "samoa_tonga": "Pacific/Apia",
    "line_islands": "Pacific/Kiritimati",
}

# the awkward places: polar day and night, the equator, the date line, the poles
EDGES = {
    "Tromso": (69.65, 18.96),
    "Longyearbyen": (78.22, 15.65),
    "McMurdo": (-77.85, 166.67),
    "Quito": (-0.18, -78.47),
    "Equator 0E": (0.0, 0.0),
    "Date line +180": (0.0, 180.0),
    "Date line -180": (-20.0, -180.0),
    "North Pole": (90.0, 0.0),
    "South Pole": (-90.0, 0.0),
}
# days either side of Tromso's polar night and midnight sun: the sun only just reaches the
# horizon, so a tiny error in elevation is a big one in minutes
TROMSO_EDGE_DAYS = [(2026, 11, 25), (2026, 11, 27), (2027, 1, 15), (2027, 1, 17),
                    (2027, 5, 18), (2027, 5, 20), (2027, 7, 22), (2027, 7, 24)]
UNSET = [0, 1, 86399, 946684800, 1609459200, 2**31 - 1, 2**32 - 1]


# ------------------------------------------------------------------ the board's numbers
_F = struct.Struct("<f")
_U = struct.Struct("<I")


def f32(x):
    # nearest single-precision value, as a C cast gives
    return _F.unpack(_F.pack(x))[0]


def B(x):
    # x as the board holds a float: single precision, then mp_obj_new_float() drops the two
    # low mantissa bits and mp_obj_float_get() refills them from the next two (REPR_C)
    u = _U.unpack(_F.pack(x))[0]
    if (u & 0x7F800000) != 0x7F800000:
        u = (u & ~3) | ((u >> 2) & 3)
    return _F.unpack(_U.pack(u))[0]


_OPS = {
    ast.Add: ("+", operator.add), ast.Sub: ("-", operator.sub), ast.Mult: ("*", operator.mul),
    ast.Div: ("/", operator.truediv), ast.FloorDiv: ("//", operator.floordiv),
    ast.Mod: ("%", operator.mod), ast.Pow: ("**", operator.pow),
    ast.LShift: ("<<", operator.lshift), ast.RShift: (">>", operator.rshift),
    ast.BitAnd: ("&", operator.and_), ast.BitOr: ("|", operator.or_),
    ast.BitXor: ("^", operator.xor),
}
_BY_SYM = {sym: fn for sym, fn in _OPS.values()}


def _num(v):
    # an operand as the board's float maths sees it: an int is cast to single precision
    return f32(v) if isinstance(v, int) else v


def _bin(sym, a, b):
    fn = _BY_SYM[sym]
    if isinstance(a, int) and isinstance(b, int):
        if sym == "/":
            return B(f32(a) / f32(b))
        if sym == "**" and b < 0:
            return B(f32(a) ** f32(b))
        return fn(a, b)  # MicroPython's ints are exact, any size
    if not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return fn(a, b)  # tuples, strings
    if sym in ("<<", ">>", "&", "|", "^"):
        raise TypeError("unsupported types for %s: float" % sym)
    return B(fn(_num(a), _num(b)))


class _ToBoard(ast.NodeTransformer):
    # every float literal through B(), every arithmetic operation through _bin()
    def visit_Constant(self, node):
        if type(node.value) is float:
            return ast.copy_location(ast.Call(ast.Name("_B", ast.Load()), [node], []), node)
        return node

    def visit_BinOp(self, node):
        self.generic_visit(node)
        sym = _OPS[type(node.op)][0]
        call = ast.Call(ast.Name("_bin", ast.Load()), [ast.Constant(sym), node.left, node.right], [])
        return ast.copy_location(call, node)

    def visit_AugAssign(self, node):
        self.generic_visit(node)
        if not isinstance(node.target, ast.Name):
            raise NotImplementedError("augmented assignment to %s" % ast.dump(node.target))
        sym = _OPS[type(node.op)][0]
        call = ast.Call(ast.Name("_bin", ast.Load()),
                        [ast.Constant(sym), ast.Name(node.target.id, ast.Load()), node.value], [])
        return ast.copy_location(ast.Assign([ast.Name(node.target.id, ast.Store())], call), node)


def _m1(fn):
    return lambda x: B(fn(_num(x)))


def _m2(fn):
    return lambda x, y: B(fn(_num(x), _num(y)))


# the board's math module: single-precision results, held as the board holds them
board_math = types.SimpleNamespace(
    pi=B(math.pi), e=B(math.e), tau=B(math.tau), inf=math.inf, nan=math.nan,
    sin=_m1(math.sin), cos=_m1(math.cos), tan=_m1(math.tan), asin=_m1(math.asin),
    acos=_m1(math.acos), atan=_m1(math.atan), sqrt=_m1(math.sqrt), exp=_m1(math.exp),
    fabs=_m1(math.fabs), radians=_m1(math.radians), degrees=_m1(math.degrees),
    atan2=_m2(math.atan2), fmod=_m2(math.fmod), copysign=_m2(math.copysign),
    pow=_m2(math.pow),
    log=lambda x, b=None: B(math.log(_num(x)) if b is None else math.log(_num(x), _num(b))),
    floor=lambda x: math.floor(_num(x)), ceil=lambda x: math.ceil(_num(x)),
    trunc=lambda x: math.trunc(_num(x)), isnan=math.isnan, isinf=math.isinf,
    isfinite=math.isfinite,
)


def board_gmtime(t):
    # the board's time.gmtime(): an int, 0 .. 2**32 - 1, seconds from 1970
    if not isinstance(t, int):
        raise TypeError("can't convert %s to int" % type(t).__name__)
    if not 0 <= t < 2**32:
        raise OverflowError("overflow converting long int to machine word")
    g = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=t)
    return (g.year, g.month, g.day, g.hour, g.minute, g.second, g.weekday(), g.timetuple().tm_yday)


def board_mktime(tup):
    # the board's time.mktime(): the tuple is utc (the RTC is), seconds from 1970
    return calendar.timegm(tuple(tup[:6]) + (0, 0, 0))


board_time = types.SimpleNamespace(gmtime=board_gmtime, mktime=board_mktime)


# --------------------------------------------------------------------- loading the code
def sun_source():
    # sun.py down to the light section: CITIES, SOUTH_RULES, place(), days(), solar()
    with open(SUN) as fh:
        lines = fh.read().split("\n")
    for i, line in enumerate(lines):
        if line.startswith("# ---") and "the light" in line:
            return "\n".join(lines[:i]) + "\n"
    return "\n".join(lines)


def load_sun(board):
    src = sun_source()
    tree = ast.parse(src, SUN)
    if board:
        tree = ast.fix_missing_locations(_ToBoard().visit(tree))
    ns = {"__name__": "sun_board" if board else "sun_pc", "_B": B, "_bin": _bin}
    if board:
        ns["float"] = lambda x=0.0: B(float(x))
    exec(compile(tree, SUN, "exec"), ns)
    ns["time"] = board_time  # both: gmtime as strict as the board's
    if board:
        ns["math"] = board_math
    return types.SimpleNamespace(**{k: v for k, v in ns.items() if not k.startswith("__")})


def load_timezones():
    # the firmware's timezones.py with a stand-in config and the board's time functions
    cfg = types.ModuleType("config")
    cfg.time_zone = "utc"
    saved = {k: sys.modules.get(k) for k in ("time", "config")}
    sys.modules["time"] = board_time
    sys.modules["config"] = cfg
    try:
        mod = types.ModuleType("timezones")
        mod.__file__ = TIMEZONES
        with open(TIMEZONES) as fh:
            exec(compile(fh.read(), TIMEZONES, "exec"), mod.__dict__)
    finally:
        for k, v in saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    return mod, cfg


class Fakes:
    # config and timezones as place() imports them on the board
    def __init__(self, tz, cfg):
        self.tz, self.cfg = tz, cfg

    def __enter__(self):
        self.saved = {k: sys.modules.get(k) for k in ("config", "timezones")}
        sys.modules["config"] = self.cfg
        sys.modules["timezones"] = self.tz
        return self

    def __exit__(self, *a):
        for k, v in self.saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v


# ------------------------------------------------------------------------ the references
import ephem  # noqa: E402

EPHEM_1970 = 25567.5  # ephem's day number of 1970-01-01 00:00 utc
SUN_BODY = ephem.Sun()


def observer(lat, lng):
    o = ephem.Observer()
    o.lat, o.lon = math.radians(lat), math.radians(lng)
    o.elevation = 0
    o.pressure = 0  # no refraction: the geometric sun
    return o


def wrap(a):
    a = math.fmod(a, 2 * math.pi)
    if a > math.pi:
        a -= 2 * math.pi
    elif a <= -math.pi:
        a += 2 * math.pi
    return a


def ref_sun(t, lat, lng):
    # geometric elevation (degrees) and hour angle (radians) of the sun's centre
    o = observer(lat, lng)
    o.date = EPHEM_1970 + t / 86400
    SUN_BODY.compute(o)
    return math.degrees(SUN_BODY.alt), wrap(float(SUN_BODY.ha))


_ages = {}


def ref_age(t):
    # the moon's real age: how far from the last new moon to the next, 0..1
    if t not in _ages:
        d = EPHEM_1970 + t / 86400
        prev = float(ephem.previous_new_moon(d))
        nxt = float(ephem.next_new_moon(d))
        _ages[t] = (d - prev) / (nxt - prev), nxt - prev
    return _ages[t]


def ref_events(day0, lat, lng):
    # PyEphem's sunrise and sunset (unix seconds) after day0, or "up"/"down" if the sun
    # doesn't cross -0.833 that day
    o = observer(lat, lng)
    o.horizon = "-0:50"
    out = []
    for fn in ("next_rising", "next_setting"):
        o.date = EPHEM_1970 + day0 / 86400
        try:
            e = getattr(o, fn)(SUN_BODY, use_center=True)
            out.append((float(e) - EPHEM_1970) * 86400)
        except ephem.AlwaysUpError:
            out.append("up")
        except ephem.NeverUpError:
            out.append("down")
    return out


def astral_event(kind, lat, lng, near):
    # Astral's sunrise or sunset nearest the time near (unix seconds), or None
    import astral
    import astral.sun
    obs = astral.Observer(latitude=lat, longitude=lng, elevation=0)
    day = dt.datetime.fromtimestamp(near, dt.timezone.utc).date()
    best = None
    for k in (-1, 0, 1):
        try:
            e = getattr(astral.sun, kind)(obs, day + dt.timedelta(days=k), tzinfo=dt.timezone.utc)
        except ValueError:
            continue
        s = e.timestamp()
        if best is None or abs(s - near) < abs(best - near):
            best = s
    return best


# --------------------------------------------------------------------- the solar() events
def crossing(sun, lat, lng, near, level=RISE, reach=600):
    # the second, near near, at which solar()'s elevation crosses level, or None
    def f(t):
        return sun.solar(t, lat, lng)[0] - level
    near = int(round(near))
    for span in (reach, 3600):
        lo, hi = near - span, near + span
        flo, fhi = f(lo), f(hi)
        if (flo < 0) != (fhi < 0):
            break
        # look for the change nearest near, a step at a time
        found = None
        step = 120
        for k in range(1, span // step + 1):
            for a, b in ((near - k * step, near - (k - 1) * step), (near + (k - 1) * step, near + k * step)):
                if (f(a) < 0) != (f(b) < 0):
                    found = (a, b)
                    break
            if found:
                break
        if found:
            lo, hi = found
            flo = f(lo)
            break
    else:
        return None
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if (f(mid) < 0) == (flo < 0):
            lo = mid
        else:
            hi = mid
    return hi


def day_profile(sun, day0, lat, lng, step=600):
    return [sun.solar(day0 + s, lat, lng)[0] for s in range(0, 86400 + 1, step)]


# ------------------------------------------------------------------------------- checks
class Worst:
    def __init__(self):
        self.v = 0.0
        self.where = ""

    def add(self, v, where):
        if abs(v) > abs(self.v):
            self.v, self.where = v, where

    def __str__(self):
        return "%+.3f  (%s)" % (self.v, self.where)


def utc(y, m, d, h=0, mi=0, s=0):
    return calendar.timegm((y, m, d, h, mi, s, 0, 0, 0))


def fmt(t):
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def check_days(sun):
    bad = 0
    base = dt.date(2000, 1, 1)
    d = dt.date(1970, 1, 1)
    while d < dt.date(2106, 3, 1):
        if sun.days(d.year, d.month, d.day) != (d - base).days:
            bad += 1
        d += dt.timedelta(days=1)
    return bad


def check_cities(sun, tz):
    problems = []
    keys = [row[0] for row in tz.ZONES]
    missing = [k for k in keys if k not in sun.CITIES]
    extra = [k for k in sun.CITIES if k not in keys]
    if missing:
        problems.append("CITIES lacks %s" % ", ".join(missing))
    if extra:
        problems.append("CITIES has keys timezones.ZONES doesn't: %s" % ", ".join(extra))
    try:
        from timezonefinder import TimezoneFinder
        finder = TimezoneFinder()
    except ImportError:
        finder = None
        print("  (timezonefinder not installed: skipping the where-is-each-city check)")
    rows = []
    for key, _, std, rule in tz.ZONES:
        if key not in sun.CITIES:
            continue
        lat, lng = sun.CITIES[key]
        if not (-90 <= lat <= 90 and -180 <= lng <= 180):
            problems.append("%s: lat/lng out of range %r" % (key, (lat, lng)))
        if rule in ("australia", "nz") and lat >= 0:
            problems.append("%s: southern rule but northern city" % key)
        if rule in ("us", "eu", "cuba", "egypt") and lat <= 0:
            problems.append("%s: northern rule but southern city" % key)
        # how far the city is from its zone's meridian: solar noon this many minutes late
        late = ((std / 4.0 - lng) * 4 + 720) % 1440 - 720
        where = finder.timezone_at(lng=lng, lat=lat) if finder else "?"
        # the city's real zone must keep the same clock as the board's zone, Jan and Jul
        same = "?"
        if finder and where:
            z = ZoneInfo(where)
            tz_cfg_key = key
            same = "yes"
            for t in (utc(2027, 1, 15, 12), utc(2027, 7, 15, 12)):
                real = int(dt.datetime.fromtimestamp(t, z).utcoffset().total_seconds() // 60)
                tz.config.time_zone = tz_cfg_key
                if real != tz.utc_offset(t):
                    same = "no (%s keeps %+d, the board %+d)" % (where, real, tz.utc_offset(t))
                    if key != "utc":
                        problems.append("%s: city in %s, which keeps a different clock" % (key, where))
                    break
        rows.append((key, lat, lng, where, late, same))
    return problems, rows


def check_local_time(tz):
    # timezones.utc_offset() against the tz database, 2026-2035: every day, and the
    # instant of every change to the second
    problems = []
    t0, t1 = utc(2026, 1, 1), utc(2036, 1, 1)
    for key, _, _, _ in tz.ZONES:
        z = ZoneInfo(IANA[key])
        tz.config.time_zone = key

        def real(t, z=z):
            return int(dt.datetime.fromtimestamp(t, z).utcoffset().total_seconds() // 60)

        def board(t):
            return tz.utc_offset(t)

        def change(f, lo, hi):
            target = f(hi)
            while hi - lo > 1:
                mid = (lo + hi) // 2
                if f(mid) == target:
                    hi = mid
                else:
                    lo = mid
            return hi

        days_bad = 0
        changes_bad = []
        t = t0
        pr = pb = None
        while t < t1:
            r, b = real(t), board(t)
            if r != b:
                days_bad += 1
            if pr is not None and (r != pr or b != pb):
                cr = change(real, t - 86400, t) if r != pr else None
                cb = change(board, t - 86400, t) if b != pb else None
                if cr != cb:
                    changes_bad.append("%s: tz database %s, board %s" % (
                        fmt(t - 86400)[:10], fmt(cr) if cr else "no change", fmt(cb) if cb else "no change"))
            pr, pb = r, b
            t += 86400
        if days_bad or changes_bad:
            problems.append("%s (%s): %d days with the wrong offset; %s" % (
                key, IANA[key], days_bad, "; ".join(changes_bad[:4]) or "changes right"))
    return problems


def sweep(board, pc, places):
    # every place, every date: sunrise and sunset, and elevation, hour angle and moon age
    # every three hours, against PyEphem; Astral's sunrise and sunset too
    w = {k: Worst() for k in ("rise", "set", "rise_astral", "set_astral", "elev", "ha",
                              "age_days", "board_vs_pc_elev", "board_vs_pc_ha", "horizon0")}
    polar = []
    misses = []
    for name, (lat, lng, std) in places.items():
        for (y, m, d) in DATES:
            day0 = utc(y, m, d) - (std * 60 if std is not None else int(round(lng * 240)))
            here = "%s %04d-%02d-%02d" % (name, y, m, d)
            # elevation, hour angle, moon age
            for h in range(0, 24, 3):
                t = day0 + h * 3600
                e, ha, age = board.solar(t, lat, lng)
                e2, ha2, _ = pc.solar(t, lat, lng)
                re, rha = ref_sun(t, lat, lng)
                w["elev"].add(e - re, "%s +%02dh" % (here, h))
                if abs(lat) < 89.9:
                    w["ha"].add(math.degrees(wrap(ha - rha)), "%s +%02dh" % (here, h))
                w["board_vs_pc_elev"].add(e - e2, "%s +%02dh" % (here, h))
                w["board_vs_pc_ha"].add(math.degrees(wrap(ha - ha2)), "%s +%02dh" % (here, h))
                rage, month = ref_age(t)
                da = age - rage
                if da > 0.5:
                    da -= 1
                elif da < -0.5:
                    da += 1
                w["age_days"].add(da * month, fmt(t))
                if not (-90 <= e <= 90 and -math.pi <= ha <= math.pi and 0 <= age <= 1):
                    misses.append("%s: out of range %r" % (here, (e, ha, age)))
            # sunrise and sunset
            ev = ref_events(day0, lat, lng)
            for kind, ref in (("rise", ev[0]), ("set", ev[1])):
                if isinstance(ref, str):
                    prof = day_profile(board, day0, lat, lng)
                    ok = all(v > RISE for v in prof) if ref == "up" else all(v < RISE for v in prof)
                    polar.append((here, kind, ref, ok, min(prof), max(prof)))
                    continue
                got = crossing(board, lat, lng, ref)
                if got is None:
                    misses.append("%s: solar() has no sun%s near %s" % (here, kind, fmt(ref)))
                    continue
                w[kind].add((got - ref) / 60, "%s %s" % (here, fmt(ref)[11:16]))
                a = astral_event("sunrise" if kind == "rise" else "sunset", lat, lng, ref)
                if a is not None and abs(a - ref) < 3600:
                    w[kind + "_astral"].add((got - a) / 60, "%s %s" % (here, fmt(a)[11:16]))
                z = crossing(board, lat, lng, ref, level=0.0, reach=1800)
                if z is not None:
                    w["horizon0"].add((z - ref) / 60, "%s %s" % (here, kind))
    return w, polar, misses


def tromso_edges(board):
    lat, lng = EDGES["Tromso"]
    rows = []
    for (y, m, d) in TROMSO_EDGE_DAYS:
        day0 = utc(y, m, d) - 3600
        ev = ref_events(day0, lat, lng)
        prof = day_profile(board, day0, lat, lng, step=300)
        ref_max = -90.0
        ref_min = 90.0
        for s in range(0, 86401, 300):
            re, _ = ref_sun(day0 + s, lat, lng)
            ref_max = max(ref_max, re)
            ref_min = min(ref_min, re)
        got = []
        for ref in ev:
            if isinstance(ref, str):
                got.append(ref)
            else:
                c = crossing(board, lat, lng, ref)
                got.append("%+.1f min" % ((c - ref) / 60) if c is not None else "none")
        rows.append(("%04d-%02d-%02d" % (y, m, d), ev, got, max(prof) - ref_max, min(prof) - ref_min))
    return rows


def check_unset(board, pc):
    out = []
    for t in UNSET:
        for lat, lng in ((51.5, -0.1), (-33.9, 151.2), (69.65, 18.96), (0.0, 180.0)):
            for sun in (board, pc):
                try:
                    e, ha, age = sun.solar(t, lat, lng)
                except Exception as exc:  # noqa: BLE001
                    out.append("t=%d at %r: %s: %s" % (t, (lat, lng), type(exc).__name__, exc))
                    continue
                if not all(math.isfinite(v) for v in (e, ha, age)) or not (
                        -90 <= e <= 90 and -math.pi <= ha <= math.pi and 0 <= age <= 1):
                    out.append("t=%d at %r: %r" % (t, (lat, lng), (e, ha, age)))
    for t in (-1, 2**32, 1.8e9):
        try:
            board.solar(t, 51.5, 0.0)
            out.append("t=%r: no error, but the board's gmtime would refuse it" % (t,))
        except (TypeError, OverflowError):
            pass  # as on the board: time.time() never gives these
    return out


def check_place(board, tz, cfg):
    problems = []
    with Fakes(tz, cfg):
        for key, _, _, _ in tz.ZONES:
            cfg.time_zone = key
            if board.place(None) != board.CITIES.get(key):
                problems.append("place() for %s gives %r" % (key, board.place(None)))
        cfg.time_zone = "uk"
        if tuple(board.place((12.5, -45.25))) != (12.5, -45.25):
            problems.append("place() doesn't keep the weather plugin's place")
        # a zone without a city (one added to the firmware later): a guess from its offset
        tz.ZONES = tz.ZONES + (("test_new", "Test", 600, "australia"), ("test_new2", "Test", -300, None))
        try:
            for key, want in (("test_new", (-45.0, 150.0)), ("test_new2", (45.0, -75.0))):
                cfg.time_zone = key
                if tuple(board.place(None)) != want:
                    problems.append("place() for a new zone %s gives %r" % (key, board.place(None)))
        finally:
            tz.ZONES = tz.ZONES[:-2]
        cfg.time_zone = "no_such_zone"
        if tuple(board.place(None)) != (45.0, 0.0):
            problems.append("place() for an unknown zone gives %r" % (board.place(None),))
        # bad saved places mustn't crash solar(): they fall back to the zone's city
        cfg.time_zone = "uk"
        for bad in (("51.5", "-0.1"), (None, None), ("x", 1), (95.0, 0.0), (float("nan"), 0.0), (51.5,)):
            try:
                p = board.place(bad)
                board.solar(utc(2027, 6, 21, 12), p[0], p[1])
                if not (-90 <= p[0] <= 90):
                    problems.append("place(%r) gives %r" % (bad, p))
            except Exception as exc:  # noqa: BLE001
                problems.append("place(%r) then solar(): %s: %s" % (bad, type(exc).__name__, exc))
    return problems


# --------------------------------------------------------------------- cap/sun_math.py
def cap_cases():
    with open(CAP) as fh:
        tree = ast.parse(fh.read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "CASES":
            return ast.literal_eval(node.value)
    raise SystemExit("no CASES in cap/sun_math.py")


def cap_line(name, t, e, ha, age):
    # exactly as cap/sun_math.py prints a case
    return "%-12s %10d %9.3f %8.4f %7.4f" % (name, t, e, ha, age)


def print_cap(board):
    # the board's expected lines and the real sun's, printed and written into
    # cap/sun_math.py's comments between its REFERENCE markers
    ours, real = [], []
    for name, tup, lat, lng in cap_cases():
        t = board_mktime(tup)
        e, ha, age = board.solar(t, lat, lng)
        ours.append(cap_line(name, t, e, ha, age))
        re, rha = ref_sun(t, lat, lng)
        real.append(cap_line(name, t, re, rha, ref_age(t)[0]))
    ours.append("epoch 1970-01-01")
    ours.append("0.1 is held as %08x" % _U.unpack(_F.pack(B(0.1)))[0])
    with open(CAP) as fh:
        text = fh.read()
    for marker, rows in (("# REFERENCE-BOARD\n", ours), ("# REFERENCE-REAL\n", real)):
        a = text.index(marker) + len(marker)
        b = text.index("# REFERENCE-END", a)
        text = text[:a] + "".join("#   %s\n" % r for r in rows) + text[b:]
    with open(CAP, "w") as fh:
        fh.write(text)
    print("board, expected:")
    print("\n".join(ours))
    print("the real sun:")
    print("\n".join(real))
    print("(written into %s)" % CAP)


# --------------------------------------------------------------------------------- main
def main():
    board = load_sun(True)
    pc = load_sun(False)
    if "--cap" in sys.argv:
        print_cap(board)
        return 0
    tz, cfg = load_timezones()
    failed = False

    print("days(): every day 1970-2106 against datetime")
    bad = check_days(board)
    print("  %s" % ("all right" if not bad else "%d days wrong" % bad))
    failed |= bad > 0

    print("\nCITIES against timezones.ZONES (late: minutes solar noon falls after 12:00 standard time)")
    problems, rows = check_cities(board, tz)
    for key, lat, lng, where, late, same in rows:
        print("  %-15s %7.2f %8.2f  %-22s late %+5.0f  same clock: %s" % (key, lat, lng, where, late, same))
    for p in problems:
        print("  PROBLEM " + p)
    failed |= bool(problems)

    print("\nplace()")
    problems = check_place(board, tz, cfg)
    for p in problems:
        print("  PROBLEM " + p)
    print("  %s" % ("all right" if not problems else "%d problems" % len(problems)))
    failed |= bool(problems)

    print("\nlocal time: timezones.utc_offset() against the tz database, 2026-2035")
    problems = check_local_time(tz)
    for p in problems:
        print("  DIFFERS " + p)
    print("  %s" % ("every zone right, every day and every change" if not problems else
                    "%d zones differ (the firmware's timezones.py, not sun.py)" % len(problems)))

    places = {k: (lat, lng, std) for (k, _, std, _) in tz.ZONES for (lat, lng) in [board.CITIES[k]]}
    places.update({k: (lat, lng, None) for k, (lat, lng) in EDGES.items()})
    print("\nsolar() in the board's numbers, %d places x %d dates (solstices, equinoxes 2026-2035)" % (
        len(places), len(DATES)))
    w, polar, misses = sweep(board, pc, places)
    print("  sunrise vs PyEphem, minutes       %s" % w["rise"])
    print("  sunset vs PyEphem, minutes        %s" % w["set"])
    print("  sunrise vs Astral, minutes        %s" % w["rise_astral"])
    print("  sunset vs Astral, minutes         %s" % w["set_astral"])
    print("  elevation vs PyEphem, degrees     %s" % w["elev"])
    print("  hour angle vs PyEphem, degrees    %s" % w["ha"])
    print("  moon age vs the true moon, days   %s" % w["age_days"])
    print("  board vs double precision, elevation degrees  %s" % w["board_vs_pc_elev"])
    print("  board vs double precision, hour angle degrees %s" % w["board_vs_pc_ha"])
    print("  (elevation 0, the centre on the horizon, vs the real sunrise/sunset, minutes: %s)" % (
        w["horizon0"],))
    for p in misses:
        print("  PROBLEM " + p)
    bad_polar = [p for p in polar if not p[3]]
    print("  no sunrise or sunset (polar day or night): %d place-days, solar() agrees on %d" % (
        len(polar), len(polar) - len(bad_polar)))
    for here, kind, ref, _, lo, hi in bad_polar:
        print("  PROBLEM %s %s: PyEphem says always %s, solar() ranges %.2f..%.2f" % (
            here, kind, ref, lo, hi))
    for k, lim in (("rise", RISE_MIN), ("set", RISE_MIN), ("elev", ELEV_DEG)):
        if abs(w[k].v) > lim:
            print("  OFF TARGET: %s" % k)
            failed = True
    failed |= bool(misses) or bool(bad_polar)

    print("\nTromso either side of polar night and midnight sun (sun only just at the horizon)")
    for day, ev, got, dmax, dmin in tromso_edges(board):
        evs = ["up" if e == "up" else "down" if e == "down" else fmt(e)[11:16] for e in ev]
        print("  %s  PyEphem rise %s set %s  solar() %s / %s   day's max elev %+.3f, min %+.3f deg" % (
            day, evs[0], evs[1], got[0], got[1], dmax, dmin))

    print("\nclock not set yet, and the ends of the board's clock (t = %s)" % ", ".join(map(str, UNSET)))
    problems = check_unset(board, pc)
    for p in problems:
        print("  PROBLEM " + p)
    print("  %s" % ("finite and in range everywhere" if not problems else "%d problems" % len(problems)))
    failed |= bool(problems)

    print("\n" + ("FAILED" if failed else "ALL CHECKS PASSED"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
