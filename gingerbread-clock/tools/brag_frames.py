"""Frames of Gingerbread Clock with the CheerLights switch on, for a video: the panel's own
128x128 pixels from the PC mock (tools/mock.py), one PNG per frame, the clock moved on
by 1000 / FPS ms a frame, so everything runs at the plugin's real speed.

    python3 tools/brag_frames.py OUT_DIR [--dry]

The CheerLights colour is set straight on the feed the plugin keeps (no polling):
COLOURS is a list of (seconds, name), in the video's time. The plugin runs WARM frames
before the first one saved, so the video can open with the knife already on its way.
--dry only prints when each moment starts and ends.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mock  # noqa: E402

OUT = sys.argv[1]
DRY = "--dry" in sys.argv
FPS = 25
SECONDS = int(sys.argv[sys.argv.index("--seconds") + 1]) if "--seconds" in sys.argv else 12
START = 1765584000 + 11 * 3600 + 12 * 60 + 58  # 11:12:58 UTC
START_MS = 300  # into that second
WARM = 33  # frames run before frame_0000 (1.32 s): the minute's knife starts 0.6 s before it
COLOURS = [(0.0, "pink"), (2.6, "cyan")]

mock.SETTINGS["cheer"] = "on"


class Feed:
    # stands in for the plugin's CheerLights feed: a colour, no network
    busy = False
    known = True
    colour = None
    serial = 0

    def due(self):
        return False

    def update(self):
        pass


class Keep:
    pass


keep = Keep()
keep.art = None
keep.feed = Feed()
sys.modules["plugins.gingerbread_clock.keep"] = keep

mock.clock["epoch"] = START
mock.clock["ms"] = START_MS
pending = [(-99 if t == 0 else t, name) for t, name in COLOURS]


def set_colours(t):
    while pending and pending[0][0] <= t:
        keep.feed.colour = VIVID[pending.pop(0)[1]]
        keep.feed.serial += 1


# the first colour is there before the plugin starts, so the face is iced in it
VIVID = {"pink": (255, 80, 150), "cyan": (0, 255, 230), "yellow": (255, 220, 0)}
set_colours(-WARM / FPS)
plugin = mock.load_plugin(os.path.join(HERE, "..", "gingerbread_clock"))
assert plugin.VIVID["pink"] == VIVID["pink"] and plugin.VIVID["cyan"] == VIVID["cyan"]

os.makedirs(OUT, exist_ok=True)
was = None
for i in range(-WARM, FPS * SECONDS):
    t = i / FPS
    mock.clock["ms"] = START_MS + (i + WARM) * 1000 // FPS
    set_colours(t)
    plugin.update()
    now = None if plugin.event is None else str(plugin.event).split()[2]
    if now != was:
        print("%5.2f s  %s -> %s  face %s" % (t, was, now, plugin.face_text))
        was = now
    if not DRY and i >= 0:
        mock.snapshot().save(os.path.join(OUT, "frame_%04d.png" % i))
print("end: face", plugin.face_text, "event", plugin.event)
