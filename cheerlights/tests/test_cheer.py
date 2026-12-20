"""Tests for cheer.py, the CheerLights helper every colour-following plugin carries a copy of.

    uv run --quiet --python 3.13 --with pytest==9.2.0 python -m pytest -q cheerlights/tests

Each test runs the helper on a fake clock (the board's 30-bit ticks, started just before they
wrap) and a fake fetch module: its AsyncFetch logs every request, and the shared state the
helper keeps on it (and the firmware's service) can be set up as wanted.
"""

import itertools
import json
import random
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[2]
MASTER = ROOT / "cheerlights" / "cheerlights" / "cheer.py"
# every plugin's copy, which must stay the same as CheerLights Scenes' own
COPIES = [
    "gingerbread-clock/gingerbread_clock/cheer.py",
    "advent-calendar/advent_calendar/cheer.py",
    "rock-clock/rock_clock/cheer.py",
    "stack-clock/stack_clock/cheer.py",
    "vortex/vortex/cheer.py",
    "starlane/starlane/cheer.py",
    "weather-scenes/weather_scenes/cheer.py",
    "luminous-tide/luminous_tide/cheer.py",
]
PERIOD = 1 << 30  # ticks_ms wraps here on the board
FRAME = 33  # ms a frame


class Clock:
    def __init__(self):
        self.ms = PERIOD - 20_000  # wraps 20 s in

    def ticks_ms(self):
        return self.ms % PERIOD

    def ticks_add(self, a, b):
        return (a + b) % PERIOD

    def ticks_diff(self, a, b):
        return (a - b + PERIOD // 2) % PERIOD - PERIOD // 2


class Net:
    """What the fake ThingSpeak answers, and every request made of it."""

    def __init__(self, clock):
        self.clock = clock
        self.colour = ("red", "#FF0000")
        self.replies = []  # scripted: "ok", an int status, an Exception, "stall", or text
        self.frames = 3  # update() calls a reply takes
        self.log = []  # (ms since start, path) of each request
        self.made = 0  # AsyncFetch objects made
        self.resets = 0


def fetch_module(net):
    class AsyncFetch:
        IDLE, FETCHING, DONE, ERROR = 0, 1, 2, 3

        def __init__(self, host, port=None, use_tls=True, timeout=None, max_bytes=None):
            assert host == "api.thingspeak.com" and not use_tls
            assert timeout and max_bytes
            net.made += 1
            self.left = 0
            self.http_status = None
            self.on_ok = self.on_err = None

        def on_complete(self, handler):
            self.on_ok = handler

        def on_error(self, handler):
            self.on_err = handler

        def fetch(self, path, interval=None):
            assert interval == 0
            if self.left:
                raise RuntimeError("Cannot interrupt a running fetch...")
            net.log.append((net.clock.ms, path))
            self.path = path
            self.reply = net.replies.pop(0) if net.replies else "ok"
            self.left = net.frames

        def reset(self):
            net.resets += 1
            self.left = 0

        def update(self):
            if not self.left:
                return self.IDLE
            if self.reply == "stall":
                return self.FETCHING
            self.left -= 1
            if self.left:
                return self.FETCHING
            if isinstance(self.reply, Exception):
                raise self.reply
            if isinstance(self.reply, int):
                self.http_status = self.reply
                if not self.on_err(self):
                    raise ConnectionError(self.reply)
                return self.ERROR
            self.http_status = 200
            if self.reply == "ok":
                name, hexrgb = net.colour
                if self.path.endswith("last.txt"):
                    self.text = hexrgb
                else:
                    self.text = json.dumps(
                        {"feeds": [{"entry_id": 1, "field1": name, "field2": hexrgb}]}
                    )
            else:
                self.text = self.reply
            self.on_ok(self)
            return self.DONE

        def to_json(self):
            return json.loads(self.text)

        @property
        def body(self):
            return memoryview(self.text.encode())

    mod = ModuleType("fetch")
    mod.AsyncFetch = AsyncFetch
    return mod


class Service:
    """The custom firmware's fetch.cheerlights, as the plugins see it."""

    def __init__(self, clock, live=True, hexrgb="#00ff00", name="green"):
        self.clock = clock
        self.live = live
        self.hex = hexrgb
        self.name = name
        self.rgb = (
            None
            if hexrgb is None
            else tuple(int(hexrgb[i : i + 2], 16) for i in (1, 3, 5))
        )
        self.serial = 0 if hexrgb is None else 1
        self.at = clock.ticks_ms()
        self.wants = 0

    def want(self):
        self.wants += 1

    def change(self, name, hexrgb):
        self.name, self.hex = name, hexrgb
        self.rgb = tuple(int(hexrgb[i : i + 2], 16) for i in (1, 3, 5))
        self.serial += 1
        self.at = self.clock.ticks_ms()


@pytest.fixture
def world(monkeypatch):
    clock = Clock()
    net = Net(clock)
    shared = fetch_module(net)  # the one fetch module every plugin's helper shares
    monkeypatch.setitem(sys.modules, "fetch", shared)
    start = clock.ms

    def load():
        # one plugin's copy of the helper: its own module, the same fetch (run from
        # its source, so no bytecode lands in the plugin folder)
        mod = ModuleType("cheer_under_test")
        exec(compile(MASTER.read_text(), str(MASTER), "exec"), vars(mod))
        mod.time = clock
        mod.fetch = shared
        return mod

    w = SimpleNamespace(clock=clock, net=net, shared=shared, load=load)
    w.since = lambda: [t - start for t, _ in net.log]
    return w


def run(w, cheer, ms, quiet=True):
    # frames for ms: update() each frame, as a plugin showing a CheerLights look does
    end = w.clock.ms + ms
    while w.clock.ms < end:
        cheer.update(quiet)
        w.clock.ms += FRAME


def away(w, ms):
    w.clock.ms += ms  # another plugin is on screen, or the settings page


# --- the copies ---------------------------------------------------------------------------
def test_the_helper_keeps_off_builtins():
    # on the board names set on builtins can't be read back with getattr: all on fetch
    import ast

    tree = ast.parse(MASTER.read_text())
    names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
    imported = {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert "builtins" not in names | imported
    assert "fetch" in imported


def test_every_plugin_carries_the_same_helper():
    master = MASTER.read_bytes()
    for copy in COPIES:
        assert (ROOT / copy).read_bytes() == master, (
            copy + " differs: run cheerlights/tools/sync_cheer.py"
        )


# --- colours ----------------------------------------------------------------------------------
@pytest.mark.parametrize(
    ("hexrgb", "name", "want"),
    [
        ("#FF0000", "red", ("#ff0000", "red")),
        (" #ff0000\n", None, ("#ff0000", "red")),  # field/2/last.txt has no name
        (None, "Warm White", ("#fdf5e6", "oldlace")),  # the old name
        ("", "old-lace", ("#fdf5e6", "oldlace")),
        ("#123456", None, ("#123456", None)),  # off the palette
        ("#123456", "", ("#123456", None)),
    ],
)
def test_colours_are_tidied_and_named(world, hexrgb, name, want):
    c = world.load().Cheer("test")
    assert c.take(hexrgb, name, 0)
    assert (c.hex, c.name, c.serial) == (*want, 1)


@pytest.mark.parametrize(
    ("hexrgb", "name"),
    [
        (None, None),
        ("red", None),
        ("#12345", ""),
        ("#GG0000", None),
        ("#-12345", None),
        (None, "darkgreen"),
        (5, 5),
    ],
)
def test_anything_else_is_not_a_colour(world, hexrgb, name):
    c = world.load().Cheer("test")
    assert not c.take(hexrgb, name, 0)
    assert (c.hex, c.name, c.serial) == (None, None, 0)


def test_serial_counts_changes_not_readings(world):
    c = world.load().Cheer("test")
    c.take("#ff0000", "red", 0)
    c.take("#FF0000", None, 1)
    assert c.serial == 1
    c.take("#008000", "green", 2)
    assert (c.serial, c.name, c.at) == (2, "green", 2)


# --- ThingSpeak, with no service --------------------------------------------------------------
def test_first_read_at_once_then_every_15_seconds(world):
    c = world.load().Cheer("test")
    c.update()
    assert world.net.log and world.since() == [0]  # the first frame on screen
    run(world, c, 200)
    assert (c.hex, c.name, c.serial) == ("#ff0000", "red", 1)
    assert world.shared.cheerlights_last[:2] == ("#ff0000", "red")
    run(world, c, 61_000)
    starts = world.since()
    assert len(starts) == 5
    gaps = [b - a for a, b in itertools.pairwise(starts)]
    # 15 s from each reply (three frames after the request), never sooner
    assert all(15_000 <= g <= 15_000 + 4 * FRAME for g in gaps)
    assert world.net.made == 1  # one connection object, made at the first read
    assert not hasattr(world.shared, "cheerlights")


def test_a_new_colour_is_seen_at_the_next_read(world):
    c = world.load().Cheer("test")
    run(world, c, 1000)
    world.net.colour = ("purple", "#800080")
    run(world, c, 13_000)
    assert c.name == "red"
    run(world, c, 2000)
    assert (c.name, c.hex, c.serial) == ("purple", "#800080", 2)


def test_no_request_starts_until_quiet(world):
    c = world.load().Cheer("test")
    run(world, c, 2500, quiet=False)  # the plugin's own start-up pause
    assert not world.net.log and world.net.made == 0
    run(world, c, 100)
    assert world.since() == [2500 + FRAME - 2500 % FRAME]


def test_a_request_under_way_is_stepped_on_in_busy_frames(world):
    c = world.load().Cheer("test")
    c.update(True)
    run(world, c, 200, quiet=False)
    assert c.name == "red" and not c.busy


def test_feeds_and_plain_text_replies(world):
    mod = world.load()
    c = mod.Cheer("test", path=mod.LAST, parse=mod.plain, timeout=4, max_bytes=64)
    world.net.colour = ("orange", "#FFA500\n")
    run(world, c, 200)
    assert world.net.log[0][1] == "/channels/1417/field/2/last.txt"
    assert (c.hex, c.name) == ("#ffa500", "orange")
    assert world.shared.cheerlights_last[:2] == ("#ffa500", "orange")


@pytest.mark.parametrize(
    "failure",
    [
        500,
        429,
        OSError(110, "ETIMEDOUT"),
        "",
        "<html>",
        '{"feeds": []}',
        '{"feeds": [{"field1": "darkgreen"}]}',
    ],
)
def test_a_failed_read_keeps_the_colour_and_retries_after_30_seconds(
    world, capsys, failure
):
    c = world.load().Cheer("test")
    run(world, c, 1000)
    assert c.name == "red"
    world.net.replies[:] = [failure, failure, failure]
    run(world, c, 120_000)
    starts = world.since()
    # read at 0 and 15 s, failing at 15 s, 45 s and 75 s, then good again at 105 s and 120 s
    assert [round(s / 1000) for s in starts] == [0, 15, 45, 75, 105, 120]
    assert c.name == "red" and c.serial == 1
    assert (
        capsys.readouterr().out.count("test: no CheerLights colour:") == 1
    )  # said once
    world.net.replies[:] = [failure]
    run(world, c, 16_000)
    assert (
        capsys.readouterr().out.count("no CheerLights colour") == 1
    )  # and again after a good read


def test_a_stalled_request_is_given_up_after_twice_the_timeout(world, capsys):
    c = world.load().Cheer("test", timeout=4)
    world.net.replies[:] = ["stall"]
    run(world, c, 7900)
    assert c.busy
    run(world, c, 200)
    assert not c.busy and world.net.resets == 1
    assert "no reply" in capsys.readouterr().out
    run(world, c, 30_000)
    assert [round(s / 1000) for s in world.since()] == [0, 38]
    assert c.name == "red"


def test_a_fetch_without_asyncfetch_is_said_once_and_tried_again(
    world, monkeypatch, capsys
):
    monkeypatch.delattr(world.shared, "AsyncFetch")
    c = world.load().Cheer("test")
    run(world, c, 70_000)
    assert c.hex is None
    assert [round(s / 1000) for s in world.since()] == []
    assert world.shared.cheerlights_asked is not None  # tried at 0, 30 and 60 s
    assert capsys.readouterr().out.count("no CheerLights colour") == 1


# --- coming on screen -------------------------------------------------------------------------
def test_back_on_screen_after_15_seconds_reads_at_once(world):
    c = world.load().Cheer("test")
    run(world, c, 5000)
    away(world, 20_000)
    run(world, c, 100)
    assert [round(s / 1000) for s in world.since()] == [0, 25]


def test_back_on_screen_sooner_waits_for_the_15_seconds(world):
    c = world.load().Cheer("test")
    run(world, c, 3000)
    away(world, 5000)
    run(world, c, 6900)
    assert len(world.net.log) == 1
    run(world, c, 200)
    assert len(world.net.log) == 2 and 15_000 <= world.since()[1] <= 15_000 + 4 * FRAME


def test_back_on_screen_after_an_error_reads_at_once(world):
    c = world.load().Cheer("test")
    world.net.replies[:] = [500]
    run(world, c, 1000)
    away(world, 16_000)
    run(world, c, 200)
    assert [round(s / 1000) for s in world.since()] == [0, 17]
    assert c.name == "red"


def test_a_request_left_going_is_finished_or_dropped_on_return(world):
    c = world.load().Cheer("test")
    c.update()  # starts a request, then the plugin goes off screen
    away(world, 2000)
    run(world, c, 200)
    assert len(world.net.log) == 1 and c.name == "red"  # still fresh: finished
    away(world, 16_000)
    c.update()
    away(world, 25_000)  # long gone: dropped, and a new one
    run(world, c, 200)
    assert len(world.net.log) == 3 and c.name == "red"


# --- sharing between plugins -------------------------------------------------------------------
def test_a_shared_read_younger_than_15_seconds_is_used_at_once(world):
    a = world.load().Cheer("a")
    b = world.load().Cheer("b")
    run(world, a, 6000)
    run(world, b, FRAME)
    assert (b.hex, b.name, b.serial) == ("#ff0000", "red", 1)  # its first frame
    assert len(world.net.log) == 1
    run(world, b, 9300)
    starts = world.since()
    assert len(starts) == 2 and 15_000 <= starts[1] - starts[0] <= 15_000 + 4 * FRAME
    assert world.net.made == 2  # b reads for itself once a's read is 15 s old


def test_a_shared_read_15_seconds_old_is_read_again(world):
    a = world.load().Cheer("a")
    b = world.load().Cheer("b")
    run(world, a, 1000)
    away(world, 15_000)
    run(world, b, FRAME)
    assert len(world.net.log) == 2


def test_a_request_another_plugin_left_going_holds_the_next(world):
    a = world.load().Cheer("a")
    b = world.load().Cheer("b")
    a.update()  # a starts a request and leaves the screen before the reply
    away(world, 1000)
    run(world, b, 13_000)
    assert len(world.net.log) == 1 and b.hex is None
    run(world, b, 1200)
    assert len(world.net.log) == 2 and b.name == "red"
    assert world.since()[1] - world.since()[0] >= 15_000


def test_a_rotation_of_plugins_never_reads_more_than_once_in_15_seconds(world):
    rnd = random.Random(1417)
    plugins = [world.load().Cheer(n) for n in "abcd"]
    colours = [
        ("red", "#ff0000"),
        ("green", "#008000"),
        ("blue", "#0000ff"),
        ("pink", "#ffc0cb"),
    ]
    seen_late = 0
    for _ in range(300):
        p = rnd.choice(plugins)
        if rnd.random() < 0.3:
            world.net.colour = rnd.choice(colours)
        if rnd.random() < 0.1:
            world.net.replies.append(rnd.choice([500, OSError("down"), "stall"]))
        run(
            world,
            p,
            rnd.choice([FRAME, 400, 3000, 9000, 14_000, 20_000, 45_000]),
            quiet=rnd.random() < 0.9,
        )
        last = getattr(world.shared, "cheerlights_last", None)
        if (
            last
            and p.hex is not None
            and world.clock.ticks_diff(world.clock.ticks_ms(), last[2]) < 15_000
        ):
            seen_late += p.hex != last[0]
        if rnd.random() < 0.5:
            away(world, rnd.choice([0, 2000, 10_000, 60_000]))
    starts = world.since()
    assert len(starts) > 100
    assert min(b - a for a, b in itertools.pairwise(starts)) >= 15_000
    assert seen_late == 0  # whoever is on screen shows the latest read


# --- the firmware's service ---------------------------------------------------------------------
def test_a_live_service_is_used_with_no_requests(world):
    s = world.shared.cheerlights = Service(world.clock)
    c = world.load().Cheer("test")
    run(world, c, 60_000)
    assert not world.net.log and world.net.made == 0
    assert c.live and (c.hex, c.name, c.serial) == ("#00ff00", "green", 1)
    assert s.wants == 60_000 // FRAME + 1  # every frame
    assert not hasattr(world.shared, "cheerlights_last")


def test_a_change_from_the_service_shows_the_same_frame(world):
    s = world.shared.cheerlights = Service(world.clock)
    c = world.load().Cheer("test")
    run(world, c, 1000)
    s.change("purple", "#800080")
    c.update()
    assert (c.hex, c.name, c.serial) == ("#800080", "purple", 2)
    s.change("cyan", "#00ffff")
    s.change("cyan", "#00ffff")
    c.update()
    assert (c.name, c.serial) == ("cyan", 3)


def test_until_the_service_is_live_thingspeak_is_read(world):
    s = world.shared.cheerlights = Service(
        world.clock, live=False, hexrgb=None, name=None
    )
    c = world.load().Cheer("test")
    run(world, c, 20_000)
    assert [round(t / 1000) for t in world.since()] == [0, 15]
    assert not c.live and c.name == "red" and s.wants > 0
    s.live = True  # connected, but no colour yet
    run(world, c, 10_500)
    assert len(world.net.log) == 3 and not c.live
    s.change("blue", "#0000ff")
    c.update()
    assert c.live and c.name == "blue"
    run(world, c, 60_000)
    assert len(world.net.log) == 3


def test_a_request_under_way_is_dropped_when_the_service_comes_up(world):
    s = world.shared.cheerlights = Service(world.clock, live=False)
    c = world.load().Cheer("test")
    c.update()
    assert c.busy
    s.live = True
    c.update()
    assert not c.busy and world.net.resets == 1 and c.name == "green"


def test_when_the_service_drops_thingspeak_takes_over(world):
    s = world.shared.cheerlights = Service(world.clock)
    c = world.load().Cheer("test")
    run(world, c, 30_000)
    s.live = False  # the broker went away
    run(world, c, 100)
    assert len(world.net.log) == 1 and c.name == "red" and not c.live
    run(world, c, 20_000)
    assert len(world.net.log) == 2
    s.live = True  # back, with the colour it had
    c.update()
    assert c.live and c.name == "green" and c.serial == 3
    run(world, c, 30_000)
    assert len(world.net.log) == 2


def test_an_object_without_want_is_not_the_service(world):
    world.shared.cheerlights = SimpleNamespace(
        live=True, hex="#00ff00", name="green", serial=1, at=0
    )
    c = world.load().Cheer("test")
    run(world, c, 200)
    assert len(world.net.log) == 1 and c.name == "red" and not c.live


def test_the_service_appearing_later_is_noticed(world):
    c = world.load().Cheer("test")
    run(world, c, 1000)
    world.shared.cheerlights = Service(world.clock, hexrgb="#ffc0cb", name="pink")
    c.update()
    assert c.live and c.name == "pink"
