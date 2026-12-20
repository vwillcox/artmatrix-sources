# Advent Calendar: the CheerLights colour, for the fairy lights and today's door, when the
# setting asks for it. A small copy of CheerLights Scenes' client (which may not be installed):
# ThingSpeak channel 1417 over plain HTTP, so there is no TLS handshake to stall a frame.
# The plugin asks only while it is on screen and at most every POLL_MS. Kept in this module,
# so the colour survives the settings page re-importing the plugin.
import time

from fetch import AsyncFetch

HOST = "api.thingspeak.com"
PATH = "/channels/1417/feeds.json?results=1"
POLL_MS = 30000
RETRY_MS = 60000

# how each colour shows on the panel: the feed's own hex values are web colours, dim or muddy
# as light, so known names get a vivid version; anything else is the hex at full brightness
VIVID = {
    "red": (255, 0, 0),
    "green": (0, 255, 0),
    "blue": (0, 48, 255),
    "cyan": (0, 255, 230),
    "white": (255, 255, 255),
    "warmwhite": (255, 190, 110),
    "oldlace": (255, 190, 110),
    "purple": (150, 0, 255),
    "magenta": (255, 0, 200),
    "yellow": (255, 220, 0),
    "orange": (255, 100, 0),
    "pink": (255, 80, 150),
}


def vivid(name, hexrgb):
    if name in VIVID:
        return VIVID[name]
    try:
        v = int(hexrgb.strip()[1:7], 16)
    except Exception:
        return None
    r, g, b = v >> 16, (v >> 8) & 255, v & 255
    m = max(r, g, b)
    if m == 0:
        return None
    return (r * 255 // m, g * 255 // m, b * 255 // m)


class Feed:
    def __init__(self):
        self.api = None
        self.busy = False
        self.asked = None  # ticks of the last poll started
        self.rgb = None  # the colour, once read
        self.name = ""
        self.serial = 0  # goes up when the colour changes

    def due(self):
        if self.busy:
            return False
        if self.asked is None:
            return True
        wait = POLL_MS if self.rgb is not None else RETRY_MS
        return time.ticks_diff(time.ticks_ms(), self.asked) >= wait

    def ask(self):
        # starts a poll. The first one can stall for a moment (the name lookup), so the
        # plugin calls this only at a natural pause
        if not self.due():
            return
        self.asked = time.ticks_ms()
        try:
            if self.api is None:
                self.api = AsyncFetch(HOST, use_tls=False, timeout=10)
                self.api.on_complete(self._done)
                self.api.on_error(self._failed)
            self.api.fetch(PATH, interval=0)
            self.busy = True
        except Exception as e:
            print("advent_calendar: cheerlights poll failed:", repr(e))
            try:
                self.api.reset()
            except Exception:
                pass
            self.busy = False

    def update(self):
        # moves a poll on, if one is running: call every frame, it's cheap
        if not self.busy:
            return
        try:
            status = self.api.update()
        except Exception as e:
            print("advent_calendar: cheerlights poll failed:", repr(e))
            self.busy = False
            return
        if status == AsyncFetch.DONE or status == AsyncFetch.ERROR:
            self.busy = False

    def _failed(self, fetch):
        print("advent_calendar: cheerlights HTTP", fetch.http_status)
        return True  # handled, don't raise

    def _done(self, fetch):
        try:
            f = fetch.to_json()["feeds"][-1]
        except Exception as e:
            print("advent_calendar: unreadable cheerlights reply:", repr(e))
            return
        name = (f.get("field1") or "").strip().lower()
        rgb = vivid(name, f.get("field2") or "")
        if rgb is not None and rgb != self.rgb:
            self.rgb = rgb
            self.name = name
            self.serial += 1


FEED = None


def get():
    global FEED
    if FEED is None:
        FEED = Feed()
    return FEED
