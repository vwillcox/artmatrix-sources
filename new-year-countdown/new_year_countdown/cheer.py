# The CheerLights colour (cheerlights.com) for an Art Matrix plugin. The same file is in every
# plugin that follows the colour: cheerlights/tools/sync_cheer.py copies it from CheerLights
# Scenes to the others, and cheerlights/tests/test_cheer.py tests it.
#
# Two ways to the colour, best first:
# 1. fetch.cheerlights, the custom firmware's MQTT-fed service. want() each frame keeps it
#    subscribed. While it is live with a colour, that colour is used the frame it changes (its
#    serial goes up) and nothing is fetched here.
# 2. Otherwise ThingSpeak channel 1417 over plain HTTP (no TLS handshake to stall a frame):
#    the first read as soon as the plugin is on screen and quiet, then every 15 s, CheerLights'
#    floor, and 30 s after a failure. Each read is shared with the other plugins as
#    fetch.cheerlights_last = (hex, name, ticks_ms): a plugin coming on screen takes one
#    younger than 15 s at once and reads again when it is 15 s old. fetch.cheerlights_asked,
#    when any plugin last started a request, keeps them all together to one request in 15 s.
#    fetch.cheerlights itself is the firmware's: it is never made here.
# All of it is kept on the firmware's fetch module (frozen, on stock firmware too, the same
# module object for every plugin): names set on builtins can't be read back with getattr.
#
# c = Cheer("my_plugin"), then c.update(quiet) every frame a CheerLights look is on screen
# (quiet: a request may start this frame; one under way is stepped on regardless). c.hex is
# "#rrggbb", c.name the palette name ("red", "oldlace"; None for a colour off the palette),
# both None until known; c.serial goes up by one with each new colour. A frame that brings no
# news allocates nothing.
import time

import fetch

HOST = "api.thingspeak.com"
FEEDS = "/channels/1417/feeds.json?results=1"  # the newest entry: name in field1, hex in field2
LAST = "/channels/1417/field/2/last.txt"  # just the hex, as plain text
EVERY_MS = 15000  # CheerLights asks for at least this between reads
RETRY_MS = 30000  # after a read that failed
BACK_MS = 1500  # no update() for longer: the plugin went off screen and came back

# the palette, as the feed and the service publish it
CODES = {
    "red": "#ff0000",
    "green": "#008000",
    "blue": "#0000ff",
    "cyan": "#00ffff",
    "white": "#ffffff",
    "oldlace": "#fdf5e6",
    "purple": "#800080",
    "magenta": "#ff00ff",
    "yellow": "#ffff00",
    "orange": "#ffa500",
    "pink": "#ffc0cb",
}
NAMES = {CODES[n]: n for n in CODES}
DIGITS = "0123456789abcdef"


def code(text):
    # "#rrggbb" in lower case, or None
    if not isinstance(text, str):
        return None
    text = text.strip().lower()
    if len(text) != 7 or text[0] != "#":
        return None
    for ch in text[1:]:
        if ch not in DIGITS:
            return None
    return text


def palette_name(text):
    # lower case, without spaces or hyphens; warmwhite is oldlace's old name
    if not isinstance(text, str):
        return None
    text = text.strip().lower().replace(" ", "").replace("-", "")
    if text == "warmwhite":
        return "oldlace"
    return text or None


def newest(api):
    # a feeds.json reply: the newest entry's hex and name
    f = api.to_json()["feeds"][-1]
    return f.get("field2"), f.get("field1")


def plain(api):
    # a field/2/last.txt reply: just the hex
    return bytes(api.body).decode(), None


class Cheer:
    def __init__(self, tag, path=FEEDS, parse=newest, timeout=10, max_bytes=8192):
        self.tag = tag  # starts the one line printed when reads start failing
        self.path = path  # may be changed between reads
        self.parse = parse  # parse(api) -> (hex, name) of a 200 reply; raises, or None, if unreadable
        self.timeout = timeout  # seconds without data before AsyncFetch gives up
        self.expire = 2000 * timeout  # ms before a request still going is given up on
        self.max_bytes = max_bytes
        self.hex = None
        self.name = None
        self.serial = 0
        self.at = None  # ticks_ms the colour was read (the service's: its last message)
        self.live = False  # the colour is the firmware service's
        self.service = None  # fetch.cheerlights as last seen
        self.usable = False  # and it has want()
        self.seen = -1  # the service's serial last taken
        self.api = None  # the AsyncFetch, made at the first read
        self.busy = False  # a request is under way
        self.asked = 0  # ticks_ms it started
        self.next_at = None  # ticks_ms of the next read; None: as soon as allowed
        self.last = None  # ticks_ms of the last update()
        self.failed = False  # the last read failed, and that has been said

    def take(self, hexrgb, name, at):
        # a colour from anywhere; True if it is one
        c = code(hexrgb)
        n = palette_name(name)
        if c is None:
            c = CODES.get(n)
            if c is None:
                return False
        if n is None:
            n = NAMES.get(c)
        self.at = at
        if c != self.hex or n != self.name:
            self.hex = c
            self.name = n
            self.serial += 1
        return True

    def update(self, quiet=True):
        now = time.ticks_ms()
        back = self.last is None or not 0 <= time.ticks_diff(now, self.last) <= BACK_MS
        self.last = now
        s = getattr(fetch, "cheerlights", None)
        if s is not self.service:
            self.service = s
            self.usable = s is not None and hasattr(s, "want")
        if self.usable:
            s.want()
            if s.live and s.hex is not None:
                if not self.live or s.serial != self.seen:
                    self.live = True
                    self.seen = s.serial
                    self.take(s.hex, s.name, s.at)
                if self.busy:
                    self.drop()  # the service is up: the read under way isn't needed
                return
        self.live = False
        if back:
            # on screen again: a read as soon as allowed, unless one is still going
            if self.busy and not 0 <= time.ticks_diff(now, self.asked) < self.expire:
                self.drop()
            if not self.busy:
                self.next_at = None
        if self.busy:
            self.step(now)
            return
        if self.next_at is not None and time.ticks_diff(now, self.next_at) < 0:
            return
        # due: a read by another plugin in the last 15 s will do, and is read again at 15 s old
        shared = getattr(fetch, "cheerlights_last", None)
        if shared is not None:
            at = shared[2]
            if 0 <= time.ticks_diff(now, at) < EVERY_MS:
                self.take(shared[0], shared[1], at)
                self.next_at = time.ticks_add(at, EVERY_MS)
                return
        asked = getattr(fetch, "cheerlights_asked", None)
        if asked is not None and 0 <= time.ticks_diff(now, asked) < EVERY_MS:
            self.next_at = time.ticks_add(asked, EVERY_MS)
            return
        if quiet:
            self.start(now)

    def start(self, now):
        self.asked = now
        fetch.cheerlights_asked = now
        try:
            api = self.api
            if api is None:
                api = fetch.AsyncFetch(
                    HOST, use_tls=False, timeout=self.timeout, max_bytes=self.max_bytes
                )
                api.on_complete(self._done)
                api.on_error(self._failed)
                self.api = api
            api.fetch(self.path, interval=0)
        except Exception as e:
            self.fail(now, e)
            return
        self.busy = True
        self.step(now)

    def step(self, now):
        if not 0 <= time.ticks_diff(now, self.asked) < self.expire:
            self.fail(now, "no reply")
            return
        try:
            self.api.update()  # _done or _failed when it ends
        except Exception as e:
            self.fail(now, e)
            return
        # a stall in the request (a name lookup) isn't the plugin going off screen
        self.last = time.ticks_ms()

    def _done(self, api):
        try:
            got = self.parse(api)
        except Exception as e:
            got = e
        now = time.ticks_ms()
        if type(got) is not tuple or not self.take(got[0], got[1], now):
            self.fail(now, got if isinstance(got, Exception) else "not a colour")
            return
        self.busy = False
        self.failed = False
        self.next_at = time.ticks_add(now, EVERY_MS)
        fetch.cheerlights_last = (self.hex, self.name, now)

    def _failed(self, api):
        self.fail(time.ticks_ms(), f"HTTP {api.http_status}")
        return True  # handled: AsyncFetch doesn't raise

    def drop(self):
        self.busy = False
        if self.api is not None:
            try:
                self.api.reset()
            except Exception:
                pass

    def fail(self, now, why):
        self.drop()
        self.next_at = time.ticks_add(now, RETRY_MS)
        if not self.failed:
            self.failed = True
            print(self.tag + ": no CheerLights colour:", why)
