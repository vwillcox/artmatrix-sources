"""Tests for CheerLights Scenes' feed.py: the history it keeps when the firmware's service is up.

    uv run --quiet --python 3.13 --with pytest==9.2.0 python -m pytest -q cheerlights/tests

The service gives only the colour now, so the first time the plugin shows with it up, one
ThingSpeak read (spaced 15 s from any other plugin's) brings the colours before it. Runs on the
fake clock and fetch module of test_cheer.py, plus a wall clock for the entries' dates.
"""

import calendar
import json
import sys
import time as real_time
from types import ModuleType

import pytest
from test_cheer import FRAME, ROOT, Service, away, world  # noqa: F401 (world: a fixture)

FEED = ROOT / "cheerlights" / "cheerlights" / "feed.py"
WALL = calendar.timegm((2026, 12, 20, 12, 0, 0))  # the board's clock (UTC) at the start
COLOURS = [
    ("red", "#FF0000"),
    ("green", "#008000"),
    ("blue", "#0000FF"),
    ("purple", "#800080"),
    ("orange", "#FFA500"),
    ("pink", "#FFC0CB"),
    ("cyan", "#00FFFF"),
    ("yellow", "#FFFF00"),
]


class Time:
    """The board's time module: the fake ticks, and a wall clock that keeps pace with them."""

    def __init__(self, clock, wall=WALL):
        self.clock = clock
        self.start = clock.ms
        self.wall = wall
        self.ticks_ms = clock.ticks_ms
        self.ticks_add = clock.ticks_add
        self.ticks_diff = clock.ticks_diff

    def time(self):
        return self.wall + (self.clock.ms - self.start) // 1000

    def gmtime(self, s):
        return real_time.gmtime(s)

    def mktime(self, t):
        assert len(t) == 8  # MicroPython's
        return calendar.timegm(t[:6])


def stamp(s):
    return real_time.strftime("%Y-%m-%dT%H:%M:%SZ", real_time.gmtime(s))


def feeds(newest, ago, count=16, last_id=500):
    # a feeds.json reply: count entries, oldest first, the newest made ago seconds before WALL
    rows = []
    for n in range(count):
        name, hexrgb = COLOURS[n % len(COLOURS)]
        rows.append({"entry_id": last_id - count + 1 + n, "field1": name, "field2": hexrgb})
    rows[-1]["field1"], rows[-1]["field2"] = newest
    for n, row in enumerate(rows):
        row["created_at"] = stamp(WALL - ago - 60 * (count - 1 - n))
    return json.dumps({"channel": {"id": 1417}, "feeds": rows})


@pytest.fixture
def scenes(world, monkeypatch):
    def load(wall=WALL):
        cheer = world.load()
        monkeypatch.setitem(sys.modules, "scenes_under_test/cheer", cheer)
        mod = ModuleType("scenes_under_test/feed")
        exec(compile(FEED.read_text(), str(FEED), "exec"), vars(mod))
        mod.time = Time(world.clock, wall)
        mod.fetch = world.shared
        return mod.Feed()

    world.feed = load
    return world


def show(w, feed, ms):
    # frames for ms with the plugin on screen
    end = w.clock.ms + ms
    while w.clock.ms < end:
        feed.update()
        w.clock.ms += FRAME


def labels(feed):
    return [text for _rgb, text in feed.history]


def paths(w):
    return [path for _t, path in w.net.log]


def test_live_service_brings_the_history_with_one_read(scenes):
    w = scenes
    w.shared.cheerlights = Service(w.clock, hexrgb="#008000", name="green")
    w.net.replies = [feeds(("green", "#008000"), ago=300)]
    feed = w.feed()
    show(w, feed, 2000)
    assert paths(w) == ["/channels/1417/feeds.json?results=16"]
    assert len(feed.history) == 16
    assert labels(feed)[0] == "GREEN"  # the service's colour, also ThingSpeak's newest
    assert not feed.fresh  # loading the history isn't news
    assert feed.cheer.live and feed.reader is None and not feed.due
    # shared with any plugin that falls back to ThingSpeak
    assert w.shared.cheerlights_last[:2] == ("#008000", "green")
    # then the service alone: no more reads, on screen or after coming back
    show(w, feed, 300_000)
    away(w, 60_000)
    show(w, feed, 60_000)
    assert len(w.net.log) == 1
    w.shared.cheerlights.change("pink", "#ffc0cb")
    show(w, feed, 1000)
    assert labels(feed)[0] == "PINK" and feed.fresh
    assert len(feed.history) == 16 and len(w.net.log) == 1


def test_newer_service_colour_stays_on_top(scenes):
    w = scenes
    svc = Service(w.clock, hexrgb="#ff0000", name="red")
    svc.at = w.clock.ticks_add(w.clock.ticks_ms(), -60_000)  # heard a minute ago
    w.shared.cheerlights = svc
    w.net.replies = [feeds(("blue", "#0000FF"), ago=600)]  # ThingSpeak's newest: 10 min old
    feed = w.feed()
    show(w, feed, 2000)
    assert len(w.net.log) == 1
    assert labels(feed)[:2] == ["RED", "BLUE"]
    assert len(feed.history) == 16  # 16 from ThingSpeak and the service's, kept to 16
    assert not feed.fresh  # red was showing already
    # red isn't on ThingSpeak yet, so if the service stops its next read takes it all afresh
    assert feed.last_id == 0 and feed.cheer.path.endswith("results=16")


def test_older_service_colour_gives_way_and_is_not_doubled(scenes):
    w = scenes
    svc = Service(w.clock, hexrgb="#ff0000", name="red")
    svc.at = w.clock.ticks_add(w.clock.ticks_ms(), -300_000)  # heard 5 min ago
    w.shared.cheerlights = svc
    w.net.replies = [feeds(("blue", "#0000FF"), ago=30)]  # a change the service hasn't had
    feed = w.feed()
    show(w, feed, 2000)
    assert labels(feed)[0] == "BLUE" and len(feed.history) == 16
    assert feed.fresh  # red was showing: blue is news
    assert feed.last_id == 500 and feed.cheer.path.endswith("results=4")
    before = list(feed.history)
    svc.change("blue", "#0000ff")  # the service catches up
    show(w, feed, 1000)
    assert feed.history == before
    assert len(w.net.log) == 1


def test_without_a_set_clock_the_service_is_taken_as_newer(scenes):
    w = scenes
    svc = Service(w.clock, hexrgb="#ff0000", name="red")
    svc.at = w.clock.ticks_add(w.clock.ticks_ms(), -300_000)
    w.shared.cheerlights = svc
    w.net.replies = [feeds(("blue", "#0000FF"), ago=30)]
    feed = w.feed(wall=calendar.timegm((2021, 1, 1, 0, 0, 0)))  # before NTP
    show(w, feed, 2000)
    assert labels(feed)[:2] == ["RED", "BLUE"]


@pytest.mark.parametrize("key", ["cheerlights_asked", "cheerlights_last"])
def test_history_read_keeps_15_s_from_another_plugins(scenes, key):
    w = scenes
    w.shared.cheerlights = Service(w.clock)
    then = w.clock.ticks_add(w.clock.ticks_ms(), -5000)  # 5 s before the plugin shows
    setattr(w.shared, key, then if key == "cheerlights_asked" else ("#0000ff", "blue", then))
    w.net.replies = [feeds(("green", "#008000"), ago=60)]
    feed = w.feed()
    show(w, feed, 9900)
    assert w.net.log == [] and feed.due
    assert labels(feed) == ["GREEN"]  # the service's colour meanwhile
    show(w, feed, 2000)
    assert w.since() and 9900 <= w.since()[0] <= 10_100
    assert len(feed.history) == 16
    show(w, feed, 60_000)
    assert len(w.net.log) == 1


def test_no_extra_read_once_thingspeak_has_given_the_history(scenes):
    w = scenes
    w.net.replies = [feeds(("green", "#008000"), ago=60)]
    feed = w.feed()
    show(w, feed, 2000)  # no service yet: cheer.py's own first read brings it
    assert len(w.net.log) == 1 and len(feed.history) == 16 and not feed.due
    w.shared.cheerlights = Service(w.clock, hexrgb="#008000", name="green")
    show(w, feed, 60_000)
    assert len(w.net.log) == 1 and len(feed.history) == 16


def test_service_up_mid_read_still_gets_the_history(scenes):
    w = scenes
    w.net.replies = ["stall", feeds(("green", "#008000"), ago=60)]
    feed = w.feed()
    show(w, feed, 1000)  # cheer.py's own read, under way
    w.shared.cheerlights = Service(w.clock, hexrgb="#008000", name="green")
    show(w, feed, 13_000)  # it is dropped; the history read waits out the 15 s
    assert len(w.net.log) == 1 and labels(feed) == ["GREEN"]
    show(w, feed, 3000)
    assert len(w.net.log) == 2 and 14_900 <= w.since()[1] <= 15_100
    assert len(feed.history) == 16
    show(w, feed, 60_000)
    assert len(w.net.log) == 2


def test_a_failed_history_read_is_not_tried_again(scenes, capsys):
    w = scenes
    w.shared.cheerlights = Service(w.clock, hexrgb="#008000", name="green")
    w.net.replies = [500]
    feed = w.feed()
    show(w, feed, 120_000)
    assert len(w.net.log) == 1 and not feed.due and feed.reader is None
    assert labels(feed) == ["GREEN"]
    assert capsys.readouterr().out.count("no CheerLights colour") == 1


def test_read_gone_stale_off_screen_is_asked_again(scenes, capsys):
    w = scenes
    w.shared.cheerlights = Service(w.clock, hexrgb="#008000", name="green")
    w.net.replies = ["stall", feeds(("green", "#008000"), ago=60)]
    feed = w.feed()
    show(w, feed, 500)
    away(w, 120_000)
    show(w, feed, 2000)
    assert len(w.net.log) == 2 and len(feed.history) == 16
    assert "no CheerLights colour" not in capsys.readouterr().out


def test_after_the_read_the_frames_skip_it(scenes):
    # the service's frames after the read: one attribute looked at, nothing called
    w = scenes
    w.shared.cheerlights = Service(w.clock)
    w.net.replies = [feeds(("green", "#008000"), ago=60)]
    feed = w.feed()
    show(w, feed, 2000)
    assert not feed.due
    feed.read_history = None  # would raise if called again
    show(w, feed, 10_000)
