"""Run the stock plugin without board I/O. Viper loops also work as plain Python."""

import html
import itertools
import json
import random
import re
import sys
from pathlib import Path
from types import ModuleType, SimpleNamespace
from typing import ClassVar

import pytest

PLUGIN = Path(__file__).parents[1] / "luminous_tide"
PERIOD = 1 << 30


class Surface(list):
    """Model the 32-bit stores used by the panel and catch clipped writes."""

    def __init__(self):
        super().__init__([0] * (128 * 128))

    def __setitem__(self, index, value):
        assert 0 <= index < len(self)
        super().__setitem__(index, value & 0xFFFFFFFF)


def load_scene(monkeypatch, cues=None, **settings):
    clock = SimpleNamespace(ms=PERIOD - 30)

    class Fetch:
        DONE, FETCHING = 2, 1
        calls: ClassVar[list] = []
        responses: ClassVar[list] = []

        def __init__(self, host, port=None, use_tls=True, **options):
            self.server = host, port, use_tls
            self.limit = options["max_bytes"]
            self.ok = self.failed = None

        def on_complete(self, handler):
            self.ok = handler

        def on_error(self, handler):
            self.failed = handler

        def fetch(self, path, **kwargs):
            assert not kwargs.get("file") and not kwargs.get("blocking")
            self.calls.append((*self.server, path))

        def update(self):
            self.reply = self.responses.pop(0)
            if isinstance(self.reply, Exception):
                raise self.reply
            if self.reply is None:
                return self.FETCHING
            if len(self.reply) > self.limit:
                raise ValueError("Response too large")
            if self.ok:
                self.ok(self)
            return self.DONE

        def to_json(self):
            return json.loads(self.reply)

        @property
        def body(self):
            return memoryview(self.reply.encode())

        def reset(self):
            self.reply = None

    clock.http = Fetch
    modules = {
        "fetch": {"AsyncFetch": Fetch, "HTTPException": ConnectionError},
        "time": {
            "ticks_ms": lambda: clock.ms % PERIOD,
            "ticks_us": lambda: clock.ms * 1000 % PERIOD,
            "ticks_add": lambda a, b: (a + b) % PERIOD,
            "ticks_diff": lambda a, b: (a - b + PERIOD // 2) % PERIOD - PERIOD // 2,
        },
        "random": {"getrandbits": random.Random(17).getrandbits},
        "micropython": {"const": int, "viper": lambda fn: fn},
        "plugin_config": {"plugin_config": lambda _, defaults: defaults | settings},
    }
    ns = {
        "__name__": "luminous_tide",
        "screen": Surface(),
        "memoryview": lambda surface: surface,
        "ptr32": lambda x: x,
        "ptr8": lambda x: x,
    }
    source = (PLUGIN / "__init__.py").read_text()
    with monkeypatch.context() as patch:
        for name, attrs in modules.items():
            shim = ModuleType(name)
            vars(shim).update(attrs)
            patch.setitem(sys.modules, name, shim)
        # A fresh artsound on the fake clock. Without a log it finds no Tiny FX.
        sound = ModuleType("luminous_tide/artsound")
        artsound = (PLUGIN / "artsound.py").read_text()
        exec(compile(artsound, "artsound", "exec"), vars(sound))
        if cues is not None:
            sound.log = lambda kind, body: cues.append(
                (clock.ms, chr(kind), bytes(body).decode())
            )
        patch.setitem(sys.modules, "luminous_tide/artsound", sound)
        # The CheerLights helper on the same clock. It keeps the colour the plugins
        # share on the fetch module, where the firmware's service is too (if a test
        # adds one).
        clock.fetch = sys.modules["fetch"]
        helper = ModuleType("luminous_tide/cheer")
        code = (PLUGIN / "cheer.py").read_text()
        exec(compile(code, "cheer", "exec"), vars(helper))
        patch.setitem(sys.modules, "luminous_tide/cheer", helper)
        exec(compile(source, "luminous_tide", "exec"), ns)
        fake_fetch = sys.modules["fetch"]
    # The same fake fetch for anything imported after the plugin has loaded.
    monkeypatch.setitem(sys.modules, "fetch", fake_fetch)
    return ns, clock


@pytest.fixture
def tide(monkeypatch):
    return load_scene(monkeypatch)


def step(scene, clock, elapsed=50):
    clock.ms = (clock.ms + elapsed) % PERIOD
    scene["update"]()


def test_no_address_plays_randomly_without_requests(tide):
    scene, clock = tide
    scene["update"]()
    assert scene["events"] and not clock.http.calls


def test_settings_examples_are_working_samples(monkeypatch):
    scene, clock = load_scene(monkeypatch, data_url="https://ocean.test")
    page = (PLUGIN / "config.html").read_text()
    examples = re.findall(r"<pre[^>]*>(.*?)</pre>", page, re.DOTALL)
    assert len(examples) == 3
    for example in examples:
        sample = html.unescape(re.sub(r"<[^>]*>", "", example))
        clock.http.responses.append(sample)
        step(scene, clock, 10000)
        assert scene["next_random"] is None
    fixed = json.loads(sample)
    assert scene["levels"](fixed) == [[70, 30, 0, 0], [0, 0, 50, 0], [0, 0, 0, 80]]


def test_saved_url_is_safe_for_a_double_quoted_attribute(monkeypatch):
    url = 'https://ocean.test/?a=4&b="><tag>'
    scene, _ = load_scene(monkeypatch, data_url=url)
    assert scene["url_value"] == "https://ocean.test/?a=4&amp;b=&quot;&gt;&lt;tag&gt;"


@pytest.mark.parametrize(("saved", "actual"), [(-1, 1), (43, 43), (86400, 3600)])
def test_poll_seconds_stay_in_the_form_range(monkeypatch, saved, actual):
    scene, _ = load_scene(monkeypatch, poll_seconds=saved)
    assert scene["poll_seconds"] == actual


def test_poll_interval_spans_clock_wrap_without_overlapping_requests(monkeypatch):
    scene, clock = load_scene(
        monkeypatch, data_url=" http://lamp.local:8123/tide?v=1&n=2 ", poll_seconds=3
    )
    clock.http.responses.extend(
        [None, '{"cyan":{"wave":85}}', '{"orange":{"wave":75}}']
    )
    scene["update"]()
    step(scene, clock, 50)
    assert scene["surge"].parent is scene["colony"][0]
    step(scene, clock, 2900)
    assert clock.http.calls == [("lamp.local", 8123, False, "/tide?v=1&n=2")]
    step(scene, clock)
    assert len(clock.http.calls) == 2


def test_zero_value_beats_random_batches_until_the_next_poll(monkeypatch):
    scene, clock = load_scene(
        monkeypatch, data_url="https://ocean.test", poll_seconds=60
    )
    clock.http.responses.append('{"orange":{"current":0}}')
    scene["update"]()
    assert clock.http.calls == [("ocean.test", 443, True, "/")]
    scene["frame"] = 200
    step(scene, clock, 10000)
    assert not scene["events"] and scene["surge"] is None


def test_stalled_request_expires_without_starting_another(monkeypatch):
    scene, clock = load_scene(
        monkeypatch, data_url="https://ocean.test", poll_seconds=1
    )
    clock.http.responses.extend([None, None, None])
    scene["update"]()
    step(scene, clock, 2000)
    assert len(clock.http.calls) == 1
    step(scene, clock, 6500)
    assert scene["events"] and len(clock.http.calls) == 1


def test_first_live_wave_survives_a_random_wave_already_in_flight(monkeypatch):
    scene, clock = load_scene(
        monkeypatch, data_url="https://ocean.test", poll_seconds=1
    )
    clock.http.responses.extend([OSError(), '{"violet":{"wave":80}}'])
    scene["update"]()
    scene["feed"](0, 3, 1)
    step(scene, clock, 1000)
    assert scene["surge"].parent is scene["colony"][0]
    for _ in range(60):
        scene["frame"] += 1
        scene["advance"]()
    assert scene["surge"].parent is scene["colony"][2]


@pytest.mark.parametrize(
    "failure",
    [
        OSError("timeout"),
        ConnectionError("HTTP 503"),
        "x" * 4097,
        "{",
        "[]",
        "{}",
        '{"unknown":{"wave":50}}',
        '{"orange":42}',
        '{"violet":{"wave":true}}',
        '{"cyan":{"wave":50},"orange":{"current":101}}',
        '{"orange":{"current":-1}}',
    ],
)
def test_bad_reply_falls_back_then_recovers(monkeypatch, failure):
    scene, clock = load_scene(monkeypatch, data_url="https://ocean.test/feed")
    clock.http.responses.extend(
        ['{"cyan":{"gather":0}}', failure, '{"violet":{"wave":80}}']
    )
    scene["update"]()
    step(scene, clock, 10000)
    assert scene["events"] and scene["surge"] is None
    step(scene, clock, 10000)
    assert scene["surge"].parent is scene["colony"][2]
    assert not scene["events"]


@pytest.mark.parametrize(
    "url",
    [
        "  ",
        "file:///data",
        "http://",
        "https://user:key@host/feed",
        "http://host:65536/",
        "http://host/feed\r\nX: 1",
    ],
)
def test_invalid_address_stays_offline(monkeypatch, url):
    scene, clock = load_scene(monkeypatch, data_url=url)
    scene["update"]()
    assert scene["events"] and not clock.http.calls


def test_each_colour_controls_its_own_effects(monkeypatch):
    scene, clock = load_scene(monkeypatch, data_url="https://ocean.test")
    clock.http.responses.append(
        '{"cyan":{"gather":70,"current":30},"orange":{"bloom":50},"violet":{"wave":80}}'
    )
    actions = []
    scene["feed"] = lambda kind, phase, amount: actions.append((kind, phase, amount))
    scene["update"]()
    for _ in range(60):
        scene["frame"] += 1
        scene["advance"]()
    assert {(k, p) for k, p, strength in actions if strength > 0} == {
        (0, 0),
        (0, 1),
        (1, 2),
        (2, 3),
    }


def test_first_frame_is_opaque_with_all_three_species(tide):
    scene, _ = tide
    scene["update"]()
    pixels = scene["screen"]
    assert all(c >> 24 == 255 for c in pixels)
    rgb = [(c & 255, (c >> 8) & 255, (c >> 16) & 255) for c in pixels]
    assert any(r > 220 and 70 < g < 190 and b < 120 for r, g, b in rgb)
    assert any(r < 130 and g > 220 and b > 200 for r, g, b in rgb)
    assert any(r > 185 and g < 150 and b > 200 for r, g, b in rgb)


def test_frame_pacing_across_ticks_wrap(tide):
    scene, clock = tide
    scene["update"]()
    initial = list(scene["screen"])
    clock.ms += 32
    scene["update"]()
    assert scene["screen"] == initial
    clock.ms += 18
    scene["update"]()
    assert scene["screen"] != initial


def test_rotation_rebinds_screen_without_replaying_hidden_time(tide):
    scene, clock = tide
    scene["update"]()
    previous = scene["screen"]
    saved = list(previous)
    scene["screen"] = Surface()
    clock.ms += 300_000
    scene["update"]()
    assert previous == saved
    assert all(scene["screen"])
    assert scene["frame"] == 2


def test_completion_spawns_a_new_jelly_of_the_same_kind(tide):
    scene, _ = tide
    count = len(scene["colony"])
    scene["feed"](2, 2, 15)
    assert len(scene["colony"]) == count + 1
    assert scene["colony"][-1].kind == 2


def test_batches_renew_after_ten_seconds_of_animation(tide):
    scene, clock = tide
    scene["update"]()
    original = scene["colony"][0].target
    assert all(0 < event[0] < 200 for event in scene["events"])
    scene["frame"] = 200
    clock.ms += 50
    scene["update"]()
    assert scene["colony"][0].target != original
    assert scene["events"]
    assert all(200 < event[0] < 400 for event in scene["events"])


def test_busy_scene_stays_bounded_and_can_draw_at_the_edges(tide):
    scene, _ = tide
    for _ in range(18):
        scene["feed"](0, 2, 48)
        scene["feed"](2, 3, 6)
    assert len(scene["colony"]) == scene["MAX_JELLIES"]
    for i, animal in enumerate(scene["colony"]):
        animal.x, animal.y = (127 if i & 1 else 0), (127 if i & 2 else 0)
    scene["render"](scene["screen"])
    assert all(c >> 24 == 255 for c in scene["screen"])


def test_diagnostic_counts_rendered_frames_and_is_opt_in(tide):
    scene, clock = tide
    assert not scene["show_fps"]
    scene["show_fps"] = True
    for _ in range(11):
        scene["update"]()
        clock.ms += 100
    assert scene["fps"] == 10
    assert 0xFFFFFFFF in scene["screen"][121 * 128 : 122 * 128]


def test_new_surface_gets_a_frame_even_within_rate_limit(tide):
    scene, clock = tide
    scene["update"]()
    scene["screen"] = Surface()
    clock.ms += 10
    scene["update"]()
    assert all(scene["screen"])


def test_error_gathers_at_parent_before_releasing(tide):
    scene, _ = tide
    scene["feed"](1, 3, 3)
    parent = scene["colony"][1]
    wave = scene["surge"]
    parent.x, parent.y = 56, 78
    scene["frame"] = wave.release - 1
    wave.advance()
    assert wave.x == 56 and wave.y == 78
    assert parent.heat > 1
    scene["frame"] = wave.release
    wave.advance()
    assert parent.pulse == 1
    parent.x += 5
    scene["frame"] += 1
    wave.advance()
    assert wave.x == 56


def test_wave_hits_each_neighbor_once_in_order_and_fades(tide):
    scene, _ = tide
    source, near, far = scene["colony"][:3]
    source.x, near.x, far.x = 20, 50, 105
    source.y = near.y = far.y = 50
    near.vx = far.vx = 0
    scene["feed"](0, 3, 5)
    wave = scene["surge"]
    for tick in range(wave.release, wave.release + 12):
        scene["frame"] = tick
        wave.advance()
    assert near.vx > 0 and far.vx == 0
    impulse = near.vx
    for tick in range(wave.release + 12, wave.release + 36):
        scene["frame"] = tick
        wave.advance()
    assert near.vx == impulse
    assert 0 < far.vx < near.vx
    scene["frame"] = 110
    scene["advance"]()
    assert scene["surge"] is None
    assert not any(scene["WAKE"])


def test_pressure_moves_water_only_at_the_front(tide):
    scene, _ = tide
    fx, fy = [2048] * 289, [2048] * 289
    scene["push_water"](fx, fy, scene["WAKE"], 64, 64, 32, 500)
    assert fx[8 * 17 + 4] < 2048 < fx[8 * 17 + 12]
    assert fy[4 * 17 + 8] < 2048 < fy[12 * 17 + 8]
    assert fx[8 * 17 + 8] == fy[0] == 2048
    assert scene["WAKE"][8 * 17 + 12] > scene["WAKE"][8 * 17 + 8]


def send_counts(scene, clock, data):
    clock.http.responses.append(json.dumps({"counts": data}))
    step(scene, clock, 10000)


def test_counts_scale_separately_and_preserve_a_busy_baseline(monkeypatch):
    scene, clock = load_scene(monkeypatch, data_url="https://ocean.test")
    for _ in range(24):
        send_counts(scene, clock, {"cyan": 5000, "orange": 2, "violet": 0})
    busy, quiet, idle = [j.target for j in scene["colony"][:3]]
    assert idle < quiet < busy < 19
    assert scene["surge"] is None
    send_counts(scene, clock, {"cyan": 5000, "orange": 23})
    assert scene["surge"].parent is scene["colony"][1]
    assert scene["colony"][0].target == busy


def test_single_spike_does_not_flatten_the_following_sample(monkeypatch):
    scene, clock = load_scene(monkeypatch, data_url="https://ocean.test")
    send_counts(scene, clock, {"cyan": 6})
    normal = scene["colony"][0].target
    send_counts(scene, clock, {"cyan": 1_000_000_000})
    peak = scene["colony"][0].target
    send_counts(scene, clock, {"cyan": 6})
    recovered = scene["colony"][0].target
    assert peak > normal + 3
    assert abs(recovered - normal) < 0.6


def test_raw_effects_can_be_mixed_with_single_counts(monkeypatch):
    scene, clock = load_scene(monkeypatch, data_url="https://ocean.test")
    send_counts(scene, clock, {"cyan": 0, "violet": {"wave": 2700}})
    assert scene["surge"].parent is scene["colony"][2]
    assert not scene["events"]


def test_local_rhythm_is_independent_of_poll_frequency(monkeypatch):
    def playback(interval):
        scene, clock = load_scene(
            monkeypatch, data_url="http://test", poll_seconds=interval
        )
        clock.http.responses.extend(['{"counts":{"cyan":20000}}'] * 10)
        actions = []
        scene["feed"] = lambda k, phase, n: actions.append(
            (scene["frame"], k, phase, n)
        )
        for tick in range(200):
            if tick % (interval * 20) == 0:
                scene["poll"](tick * 50)
            scene["advance"]()
            scene["frame"] += 1
        return actions

    actions = playback(10)
    assert actions == playback(1)
    assert {k for _, k, _, _ in actions} == {0}
    assert {phase for _, _, phase, _ in actions} == {0, 1, 2}
    assert any(tick > 120 for tick, *_ in actions)


def test_counts_zero_quiets_activity_and_bad_input_recovers(monkeypatch):
    scene, clock = load_scene(monkeypatch, data_url="https://ocean.test")
    send_counts(scene, clock, {"cyan": 800})
    send_counts(scene, clock, {"cyan": -1})
    assert scene["events"]
    send_counts(scene, clock, {"cyan": 0})
    actions = []
    scene["feed"] = lambda *args: actions.append(args)
    for _ in range(205):
        scene["advance"]()
        scene["frame"] += 1
    assert not actions
    assert not scene["events"]


def test_fixed_sample_after_counts_uses_original_wave_rules(monkeypatch):
    scene, clock = load_scene(monkeypatch, data_url="https://ocean.test")
    send_counts(scene, clock, {"cyan": 7000})
    clock.http.responses.append('{"orange":{"wave":35}}')
    step(scene, clock, 10000)
    assert scene["surge"].parent is scene["colony"][1]


@pytest.mark.parametrize("bad", [True, 4.5, "3", None, {"gather": -1}, {}])
def test_invalid_counts_use_random_playback_without_training(monkeypatch, bad):
    scene, clock = load_scene(monkeypatch, data_url="https://ocean.test")
    send_counts(scene, clock, {"cyan": bad})
    assert scene["events"]
    send_counts(scene, clock, {"cyan": 10_000})
    assert scene["surge"] is None


def test_auto_wave_needs_a_real_jump_and_time_to_recover(monkeypatch):
    scene, clock = load_scene(monkeypatch, data_url="http://test")
    for tick, value in [(0, 1), (20, 6), (40, 18), (115, 54), (205, 162)]:
        scene["frame"] = tick
        send_counts(scene, clock, {"orange": value})
        if tick == 40 or tick == 205:
            assert scene["surge"].parent is scene["colony"][1]
        else:
            assert scene["surge"] is None


@pytest.mark.parametrize("value", [-1, 101, True, "90", 50.5])
def test_bad_tide_rejects_the_entire_sample(monkeypatch, value):
    scene, clock = load_scene(monkeypatch, data_url="http://test")
    clock.http.responses.append(json.dumps({"counts": {"cyan": 9}, "tide": value}))
    step(scene, clock)
    assert scene["next_random"] is not None
    assert scene["count_feed"] is None


def test_tide_rises_and_recedes_across_modes(monkeypatch):
    scene, clock = load_scene(monkeypatch, data_url="http://test")
    clock.http.responses.append('{"tide":100,"counts":{"orange":4}}')
    step(scene, clock)
    assert 40 < scene["tide"] < 45
    for _ in range(150):
        scene["advance"]()
        scene["frame"] += 1
    assert scene["tide"] > 97
    clock.http.responses.append('{"tide":0,"cyan":{"current":60}}')
    step(scene, clock, 10000)
    assert scene["tide"] > 95
    assert scene["tide_target"] == 0
    clock.http.responses.append("broken")
    step(scene, clock, 10000)
    assert scene["tide_target"] == 40


def test_tide_changes_water_current_and_hatch_rate_without_error_waves(monkeypatch):
    def run(level):
        scene, _ = load_scene(monkeypatch)
        scene["accept_feed"](
            {"tide": level, "counts": {"cyan": 12, "orange": 6, "violet": 8}}
        )
        population = []
        for i in range(600):
            scene["advance"]()
            scene["frame"] += 1
            if i > 250:
                population.append(len(scene["colony"]))
        scene["render"](scene["screen"])
        assert scene["surge"] is None
        assert all(p >> 24 == 255 for p in scene["screen"])
        assert 3 <= min(population) <= max(population) <= scene["MAX_JELLIES"]
        return (
            sum(population) / len(population),
            sum((c >> 8) & 255 for c in scene["WATER"]),
            sum(abs(v - 2048) for v in scene["FIELD_X"]),
        )

    ebb, normal, peak, storm = [run(t) for t in (5, 40, 80, 100)]
    assert ebb[0] < normal[0] < peak[0] <= storm[0]
    assert ebb[1] < normal[1] < peak[1]
    assert ebb[2] < peak[2]
    assert storm[0] >= 10


def test_tide_does_not_spawn_without_blooms(tide):
    scene, _ = tide
    scene["accept_feed"]({"tide": 100, "counts": {"cyan": {"current": 100}}})
    for _ in range(540):
        scene["advance"]()
        scene["frame"] += 1
    assert len(scene["colony"]) == 3


def test_bioluminescence_bends_with_the_live_current_and_leaves_the_reef_intact(tide):
    scene, _ = tide

    def paint(flow, strength):
        pixels = Surface()
        scene["ribbons"](
            pixels, scene["REEF"], scene["SIN"], flow, scene["DUST"], 176, strength
        )
        return pixels

    still = [2048] * 289
    assert not any(paint(still, 0))
    lit = paint(still, 20)
    assert sum(bool(c) for c in lit) > 200
    assert not any(
        c and (rock >> 24) for c, rock in zip(lit, scene["REEF"], strict=True)
    )
    assert lit != paint([2200] * 289, 20)


def test_reef_lookup_preserves_open_water_depth_and_opaque_coral(tide):
    scene, _ = tide
    rocks = [0] * 16384
    rocks[100] = 0xFF0763FA
    lookup = rocks.copy()
    scene["map_depth"](lookup)
    for i, rock in enumerate(rocks):
        x, y = i % 128, i // 128
        assert lookup[i] == (rock or min(127, y + abs(x - 58) // 4) * 16)


THINGSPEAK = ("api.thingspeak.com", None, False, "/channels/1417/field/2/last.txt")


def frames(scene, clock, count):
    # Animate and listen without drawing. The sound clock follows the frames.
    for _ in range(count):
        clock.ms = (clock.ms + 50) % PERIOD
        scene["advance"]()
        if scene["snd"] is not None:
            scene["hear"]()
        scene["frame"] += 1


@pytest.mark.parametrize(
    ("reply", "colour"),
    [
        (b"#FF0000", 0xFF0000),
        (b"#ff0000\n", 0xFF0000),
        (b" #008000\r\n", 0x00FF00),
        (b"#800080", 0x9600FF),
        (b"#123456", 0x359AFF),
    ],
)
def test_cheerlights_reply_becomes_a_bright_light_colour(tide, reply, colour):
    scene, _ = tide
    assert scene["cheer_colour"](memoryview(reply)) == colour


@pytest.mark.parametrize(
    "reply",
    [
        *(b"", b"red", b"#12345", b"#1234567", b"#GG0000", b"#-12345", b"#ff_000"),
        *(b"#000000", b"#0a0a0a", b"\xff\xfe#ff0000", b"<html>#ff0000</html>"),
    ],
)
def test_cheerlights_rejects_anything_but_a_visible_hex_colour(tide, reply):
    scene, _ = tide
    with pytest.raises(ValueError):
        scene["cheer_colour"](reply)


def test_cheerlights_is_off_by_default(tide):
    scene, clock = tide
    water = list(scene["WATER"])
    for _ in range(60):
        step(scene, clock)
    assert scene["cheer_feed"] is None and scene["STILL_WATER"] is None
    assert not clock.http.calls
    assert list(scene["WATER"]) == water


def polls(scene, clock, ms):
    # The reef on screen for ms, reading the colour each frame, without drawing.
    for _ in range(ms // 50):
        clock.ms = (clock.ms + 50) % PERIOD
        scene["cheer_poll"]()
        scene["advance"]()
        scene["frame"] += 1


def test_cheerlights_waits_for_the_screen_then_reads_every_15_seconds(monkeypatch):
    scene, clock = load_scene(monkeypatch, cheerlights=True)
    clock.http.responses.extend(["#FF0000", "#ff0000"])
    scene["frame"] = 49
    scene["cheer_poll"]()
    assert not clock.http.calls
    scene["frame"] = 50
    scene["cheer_poll"]()
    assert clock.http.calls == [THINGSPEAK]
    assert scene["cheer_next"] == 0xFF0000
    scene["advance"]()
    assert scene["cheer_rgb"] == 0xFF0000 and scene["cheer_ease"] == 50
    polls(scene, clock, 14_950)
    assert len(clock.http.calls) == 1
    polls(scene, clock, 50)
    assert len(clock.http.calls) == 2
    assert scene["cheer_next"] is None  # the same colour changes nothing
    assert clock.fetch.cheerlights_last[:2] == ("#ff0000", "red")


def test_a_colour_another_plugin_just_read_is_used_at_once(monkeypatch):
    scene, clock = load_scene(monkeypatch, cheerlights=True)
    clock.fetch.cheerlights_last = ("#ffa500", "orange", clock.ms - 10_000)
    scene["cheer_poll"]()
    assert not clock.http.calls and scene["cheer_next"] == 0xFF6400
    scene["frame"] = 50
    clock.http.responses.append("#800080")
    polls(scene, clock, 4950)
    assert not clock.http.calls  # its own read when that one is 15 seconds old
    polls(scene, clock, 50)
    assert clock.http.calls == [THINGSPEAK] and scene["cheer_rgb"] == 0x9600FF


def test_the_firmware_service_needs_no_requests(monkeypatch):
    scene, clock = load_scene(monkeypatch, cheerlights=True)
    service = SimpleNamespace(
        live=True, hex="#00ff00", name="green", serial=1, at=0, want=lambda: None
    )
    clock.fetch.cheerlights = service
    scene["frame"] = 50
    polls(scene, clock, 60_000)
    assert not clock.http.calls and scene["cheer_rgb"] == 0x00FF00
    service.hex, service.name, service.serial = "#ff00ff", "magenta", 2
    scene["cheer_poll"]()
    assert scene["cheer_next"] == 0xFF00C8  # the frame it changed
    service.live = False  # the broker went away: ThingSpeak at once
    clock.http.responses.append("#0000ff")
    polls(scene, clock, 50)
    assert clock.http.calls == [THINGSPEAK]


def test_light_shafts_ease_into_the_colour_and_the_jellies_keep_theirs(monkeypatch):
    scene, clock = load_scene(monkeypatch, cheerlights=True)
    water, ink = list(scene["WATER"]), list(scene["PARTICLE_INK"])
    rebuilds = []
    rebuild = scene["light_water"]
    scene["light_water"] = lambda *args: rebuilds.append(args[2:]) or rebuild(*args)
    scene["cheer_seen"](0xFF0000)
    frames(scene, clock, 40)
    assert scene["cheer_ease"] is None
    # A few rebuilds that swell on the way, then the colour itself.
    assert len(rebuilds) == scene["CHEER_STEPS"]
    middle = (scene["OWN_LIGHT"][0] + rebuilds[-1][0]) / 2
    assert rebuilds[2][0] > 1.3 * middle
    assert rebuilds[-1] == scene["cheer_light"](0xFF0000)
    lit = scene["WATER"][15]  # the surface in a full shaft
    assert (lit & 255) > 150 and (lit & 255) > (lit >> 8) & 255
    assert (water[15] & 255) < 40
    for depth in range(128):
        # Between the shafts and in the deep the water is as it was.
        assert scene["WATER"][depth * 16] == water[depth * 16]
    assert list(scene["WATER"][127 * 16 :]) == water[127 * 16 :]
    assert list(scene["PARTICLE_INK"]) == ink
    assert all(c >> 24 == 255 for c in scene["WATER"])


def test_own_light_rebuilds_the_original_water(monkeypatch):
    scene, _ = load_scene(monkeypatch, cheerlights=True)
    lut = scene["words"](128 * 16)
    scene["light_water"](lut, scene["STILL_WATER"], *scene["OWN_LIGHT"])
    for a, b in zip(lut, scene["BASE_WATER"], strict=True):
        assert all(abs(((a >> s) & 255) - ((b >> s) & 255)) <= 1 for s in (0, 8, 16))


def test_new_colour_eases_from_wherever_the_light_is(monkeypatch):
    scene, clock = load_scene(monkeypatch, cheerlights=True)
    scene["cheer_seen"](0xFF0000)
    frames(scene, clock, 16)
    halfway = scene["cheer_now"]
    assert halfway not in (scene["OWN_LIGHT"], scene["cheer_light"](0xFF0000))
    scene["cheer_seen"](0x00FF00)
    frames(scene, clock, 1)
    assert scene["cheer_from"] == halfway
    frames(scene, clock, 40)
    assert scene["cheer_now"] == scene["cheer_light"](0x00FF00)
    scene["cheer_seen"](0xFF0000)
    scene["cheer_seen"](0x00FF00)  # changed back before it showed
    frames(scene, clock, 1)
    assert scene["cheer_ease"] is None


@pytest.mark.parametrize(
    "failure",
    [
        OSError("timeout"),
        ConnectionError("HTTP 404"),
        "",
        "red",
        "<html>",
        "#00000",
        "#" + "f" * 64,
    ],
)
def test_bad_or_missing_colour_keeps_the_light(monkeypatch, capsys, failure):
    scene, clock = load_scene(monkeypatch, cheerlights=True)
    water = list(scene["WATER"])
    clock.http.responses.extend([failure, "#00FF00", "garbage"])
    scene["frame"] = 50
    polls(scene, clock, 40 * 50)
    assert scene["cheer_rgb"] is None and list(scene["WATER"]) == water
    assert not scene["cheer_feed"].busy
    polls(scene, clock, 29_900 - 40 * 50)
    assert len(clock.http.calls) == 1  # tried again 30 seconds after a failure
    polls(scene, clock, 40 * 50)
    assert len(clock.http.calls) == 2 and scene["cheer_rgb"] == 0x00FF00
    shafts = list(scene["WATER"])
    polls(scene, clock, 15_000)
    assert len(clock.http.calls) == 3
    assert scene["cheer_rgb"] == 0x00FF00 and list(scene["WATER"]) == shafts
    assert capsys.readouterr().out.count("Luminous Tide: no CheerLights colour") == 2


def test_black_is_read_but_has_no_light_to_give(monkeypatch, capsys):
    scene, clock = load_scene(monkeypatch, cheerlights=True)
    water = list(scene["WATER"])
    clock.http.responses.extend(["#000000", "#0000ff"])
    scene["frame"] = 50
    polls(scene, clock, 14_950)
    assert len(clock.http.calls) == 1 and scene["cheer_rgb"] is None
    assert list(scene["WATER"]) == water and not capsys.readouterr().out
    polls(scene, clock, 100)
    assert len(clock.http.calls) == 2 and scene["cheer_rgb"] == 0x0030FF


def test_stalled_colour_request_expires_and_waits_30_seconds(monkeypatch):
    scene, clock = load_scene(monkeypatch, cheerlights=True)
    clock.http.responses.extend([None] * 200)
    scene["frame"] = 50
    polls(scene, clock, 8000)
    assert scene["cheer_feed"].busy  # eight seconds after it started
    polls(scene, clock, 50)
    assert not scene["cheer_feed"].busy
    clock.http.responses.clear()
    clock.http.responses.append("#FF0000")
    polls(scene, clock, 29_900)
    assert len(clock.http.calls) == 1
    polls(scene, clock, 200)
    assert len(clock.http.calls) == 2 and scene["cheer_rgb"] == 0xFF0000


def test_feed_and_cheerlights_never_overlap(monkeypatch):
    scene, clock = load_scene(
        monkeypatch, data_url="http://lamp.local/tide", poll_seconds=1, cheerlights=True
    )
    http = clock.http
    replies = {"lamp.local": '{"counts":{"cyan":30}}', "api.thingspeak.com": "#FFA500"}
    waits = {}

    def update(self):
        # Each request takes a few frames, the colour longer than the feed.
        host = self.server[0]
        waits[host] = waits.get(host, 4 if host == "lamp.local" else 7) - 1
        if waits[host] > 0:
            return self.FETCHING
        del waits[host]
        self.reply = replies[host]
        if self.ok:
            self.ok(self)
        return self.DONE

    http.update = update
    for _ in range(75):
        step(scene, clock)
        assert not (scene["fetching"] and scene["cheer_feed"].busy)
    hosts = [call[0] for call in http.calls]
    assert hosts.count("api.thingspeak.com") == 1 and hosts.count("lamp.local") >= 3
    assert scene["cheer_rgb"] == 0xFF6400 and scene["next_random"] is None
    assert all(c >> 24 == 255 for c in scene["screen"])


def test_sound_setting_off_makes_no_sound_object(monkeypatch):
    cues = []
    scene, clock = load_scene(monkeypatch, cues=cues, sound="off")
    assert scene["sound_level"] == "off" and scene["snd"] is None
    for _ in range(5):
        step(scene, clock)
    assert not cues and all(c >> 24 == 255 for c in scene["screen"])


@pytest.mark.parametrize("saved", ["on", "quiet", "loud", ""])
def test_sound_is_on_unless_switched_off(monkeypatch, saved):
    scene, _ = load_scene(monkeypatch, sound=saved)
    assert scene["sound_level"] == "on" and scene["snd"] is not None


def test_without_a_tiny_fx_nothing_is_sent(tide):
    scene, clock = tide
    for _ in range(5):
        step(scene, clock)
    assert not scene["snd"].present and not scene["snd"].beds


def test_sea_sounds_follow_the_scene_and_stay_gentle(monkeypatch):
    cues = []
    scene, clock = load_scene(monkeypatch, cues=cues, cheerlights=True)
    frames(scene, clock, 120)
    while scene["surge"] is not None:
        frames(scene, clock, 1)
    heard = len(cues)
    scene["wash_at"] = 0
    scene["feed"](1, 3, 4)  # an orange wave washes as it breaks
    frames(scene, clock, scene["surge"].release - scene["frame"])
    assert not any("s_wash" in body for _, _, body in cues[heard:])
    frames(scene, clock, 1)
    assert sum("s_wash" in body for _, _, body in cues[heard:]) == 1
    while scene["surge"] is not None:
        frames(scene, clock, 1)
    heard = len(cues)
    scene["feed"](2, 3, 2)  # the next one, soon after, breaks quietly
    frames(scene, clock, scene["surge"].release - scene["frame"] + 1)
    assert not any("s_wash" in body for _, _, body in cues[heard:])
    heard = len(cues)
    scene["cheer_seen"](0xFF00C8)  # and so does the light changing colour
    frames(scene, clock, 1)
    assert sum("s_wash" in body for _, _, body in cues[heard:]) == 1
    frames(scene, clock, 6000 - scene["frame"])
    lines = [(ms, line) for ms, kind, body in cues for line in body.split("\n")]
    assert lines[0][1] == "v 100"
    # Only the sea: calm water and the waves overhead, a little louder with the
    # tide, then bubbles and the wash of the waves. No fish, no whales.
    beds = [line.split() for _, line in lines if line.startswith("b ")]
    # Coming on screen clears every slot first, so nothing another plugin left
    # playing carries on under the reef.
    clears = [b for b in beds if b[2] == "-"]
    assert {b[1] for b in clears} == {"0", "1", "2", "3"}
    beds = [b for b in beds if b[2] != "-"]
    assert {(b[1], b[2]) for b in beds} == {("0", "t_reef"), ("1", "t_surf")}
    for _, _slot, name, gain, fade in beds:
        low, high = (0.58, 0.64) if name == "t_reef" else (0.45, 0.5)
        assert int(low * 255) <= int(gain) <= int(high * 255) and fade == "3000"
    plays = [line.split()[1:] for _, line in lines if line.startswith("p ")]
    times = [ms for ms, line in lines if line.startswith("p ")]
    names = [name for name, _, _ in plays]
    assert set(names) == {"s_wash", *scene["BUBBLES"]}
    assert names.count("s_wash") >= 2
    bubbles = [
        (ms, int(gain))
        for ms, (name, gain, _) in zip(times, plays, strict=True)
        if name != "s_wash"
    ]
    # Five minutes: bubbling every 6 to 16 seconds, a few more as the colony
    # stirs, and never two within three seconds.
    assert 18 <= len(bubbles) <= 55
    assert all(int(0.15 * 255) <= g <= int(0.24 * 255) for _, g in bubbles)
    at = [ms for ms, _ in bubbles]
    assert min(b - a for a, b in itertools.pairwise(at)) >= 3000
    assert max(b - a for a, b in itertools.pairwise(at)) <= 19_100  # 16 s, or a wash
    assert max(sum(t <= u < t + 5000 for u in times) for t in times) <= 3


def test_sound_trouble_never_reaches_the_frame(monkeypatch, capsys):
    scene, clock = load_scene(monkeypatch, cues=[])

    def broken():
        raise OSError("bus")

    scene["snd"].update = broken
    for _ in range(3):
        step(scene, clock)
    assert scene["frame"] == 3 and all(c >> 24 == 255 for c in scene["screen"])
    assert capsys.readouterr().out.count("Luminous Tide sound") == 1


def test_settings_page_only_reads_what_the_plugin_has(tide):
    scene, _ = tide
    page = (PLUGIN / "config.html").read_text()
    for name in set(re.findall(r"placeholder\.(\w+)", page)):
        assert name in scene
    assert 'name="cheerlights"' in page
    assert 'name="sound" value="on"' in page and 'name="sound" value="off"' in page
