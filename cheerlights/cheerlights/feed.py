# The CheerLights colour, from its public ThingSpeak channel (1417) over plain HTTP, so
# there is no TLS handshake to stall a frame. Polled only while the plugin is on screen
# (update() drives it): the recent colours on the first poll, then the last few every
# POLL_MS, telling new entries apart by their entry_id.
import time

from fetch import AsyncFetch

HOST = "api.thingspeak.com"
PATH = "/channels/1417/feeds.json?results=%d"
FIRST = 16  # colours asked for on the first poll: the history
LATER = 4  # and on every poll after it
POLL_MS = 15000
RETRY_MS = 30000
KEEP = 16  # recent colours kept, newest first

# How each CheerLights colour shows on the panel. The feed's own hex values are web
# colours (green is #008000, purple #800080), dim or muddy as light, so known names get
# a vivid version; anything else is the hex scaled up to full brightness.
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
NAMES = {"warmwhite": "WARM WHITE", "oldlace": "WARM WHITE"}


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


def label(name, hexrgb):
    if name in NAMES:
        return NAMES[name]
    if name in VIVID:
        return name.upper()
    return hexrgb.strip().upper()[:7]


class Feed:
    # kept in this module, so the colours survive the settings page re-importing the plugin
    def __init__(self):
        self.api = AsyncFetch(HOST, use_tls=False, timeout=10)
        self.api.on_complete(self._done)
        self.api.on_error(self._failed)
        self.busy = False
        self.next_at = None
        self.last_id = 0
        self.loaded = False
        self.history = []  # (rgb, label), newest first
        self.serial = 0  # counts readings that brought a new colour
        self.fresh = False  # the newest colour is news, not the first reading
        self.ok = False  # the last poll worked

    def now(self):
        # poll at once, as when the plugin comes back on screen
        if not self.busy:
            self.next_at = None

    def update(self):
        t = time.ticks_ms()
        if not self.busy:
            if self.next_at is not None and time.ticks_diff(t, self.next_at) < 0:
                return
            try:
                self.api.fetch(PATH % (LATER if self.loaded else FIRST), interval=0)
            except Exception:
                self.api.reset()
                self.next_at = time.ticks_add(t, RETRY_MS)
                return
            self.busy = True
        try:
            status = self.api.update()
        except Exception as e:
            print("cheerlights: poll failed:", repr(e))
            self.busy = False
            self.ok = False
            self.next_at = time.ticks_add(t, RETRY_MS)
            return
        if status == AsyncFetch.DONE or status == AsyncFetch.ERROR:
            self.busy = False

    def _failed(self, fetch):
        print("cheerlights: HTTP", fetch.http_status)
        self.ok = False
        self.next_at = time.ticks_add(time.ticks_ms(), RETRY_MS)
        return True  # handled, don't raise

    def _done(self, fetch):
        self.next_at = time.ticks_add(time.ticks_ms(), POLL_MS)
        try:
            feeds = fetch.to_json()["feeds"]
        except Exception as e:
            print("cheerlights: unreadable reply:", repr(e))
            return
        self.ok = True
        new = []
        for f in feeds:  # oldest first
            eid = f.get("entry_id") or 0
            name = (f.get("field1") or "").strip().lower()
            hexrgb = f.get("field2") or ""
            rgb = vivid(name, hexrgb)
            if rgb is None or eid <= self.last_id:
                continue
            new.append((eid, rgb, label(name, hexrgb)))
        if not new:
            return
        first = self.last_id == 0
        if self.loaded and len(new) >= LATER and new[0][0] > self.last_id + 1:
            # more came in than this poll asked for: read the history again next time
            self.loaded = False
            self.next_at = None
        else:
            self.loaded = True
        self.last_id = new[-1][0]
        for _eid, rgb, name in new:
            self.history.insert(0, (rgb, name))
        del self.history[KEEP:]
        # only the newest is announced; on the first reading nothing is news
        self.fresh = not first
        self.serial += 1


FEED = None


def get():
    global FEED
    if FEED is None:
        FEED = Feed()
    return FEED
