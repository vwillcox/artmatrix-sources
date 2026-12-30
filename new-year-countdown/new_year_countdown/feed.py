# From CheerLights Scenes, with update(quiet): no read starts in the last minute (a name
# lookup can stall a frame, and the seconds are being counted).
#
# The CheerLights colour and the recent ones before it. cheer.py, the helper every
# CheerLights plugin carries, gets the colour: from the custom firmware's CheerLights service
# the moment it changes, or else from the public ThingSpeak channel (1417) over plain HTTP
# every 15 s while the plugin is on screen. The ThingSpeak reads also bring the history: the
# recent colours on the first read, then the last few, telling new entries apart by their
# entry_id. A colour from anywhere else (the service, or another plugin's read) goes on top.
# The service gives only the colour now, so the first time the plugin shows with it up (and
# no ThingSpeak read has brought the history yet) one read, spaced 15 s from any other
# plugin's, brings the colours before it; after that the service alone.
import time

import fetch

CHEER = __import__(__name__.rsplit("/", 1)[0] + "/cheer")

PATH = "/channels/1417/feeds.json?results=%d"
FIRST = 16  # colours asked for on the first read: the history
LATER = 4  # and on every read after it
FIRST_PATH = PATH % FIRST
LATER_PATH = PATH % LATER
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


def entry_age(entry):
    # seconds since a ThingSpeak entry was made ("2026-12-20T10:15:30Z"), by the board's
    # clock (UTC, set by NTP); None before the clock is set, or if it can't be told
    try:
        now = time.time()
        if time.gmtime(now)[0] < 2025:
            return None
        t = entry["created_at"]
        day = (int(t[0:4]), int(t[5:7]), int(t[8:10]))
        return now - time.mktime(day + (int(t[11:13]), int(t[14:16]), int(t[17:19]), 0, 0))
    except Exception:
        return None


class Feed:
    # kept in this module, so the colours survive the settings page re-importing the plugin
    def __init__(self):
        self.cheer = CHEER.Cheer("new_year_countdown", FIRST_PATH, self._parse)
        self.last_id = 0  # the newest entry_id read; 0: the next read takes the history afresh
        self.loaded = False
        self.history = []  # (rgb, label), newest first
        self.serial = 0  # counts readings that brought a new colour
        self.fresh = False  # the newest colour is news, not the first reading
        self.seen = 0  # cheer's serial last looked at
        self.parsed = False  # this update's news came from a ThingSpeak read, already in history
        self.due = True  # no ThingSpeak read has brought the history yet
        self.reader = None  # the Cheer making the one history read while the service is up

    def update(self, quiet=True):
        # every frame the plugin is on screen: cheap unless there's news
        c = self.cheer
        self.parsed = False
        c.update(quiet)
        if c.serial != self.seen:
            self.seen = c.serial
            if not self.parsed:
                self.add(c.name, c.hex)
        if self.due and ((quiet and c.live) or self.reader is not None):
            self.read_history()

    def read_history(self):
        # the one ThingSpeak read made while the service is up, for the colours before its own
        now = time.ticks_ms()
        r = self.reader
        if r is None:
            # none within 15 s of another plugin's read, as with every read
            asked = getattr(fetch, "cheerlights_asked", None)
            if asked is not None and 0 <= time.ticks_diff(now, asked) < CHEER.EVERY_MS:
                return
            shared = getattr(fetch, "cheerlights_last", None)
            if shared is not None and 0 <= time.ticks_diff(now, shared[2]) < CHEER.EVERY_MS:
                return
            r = self.reader = CHEER.Cheer("new_year_countdown history", FIRST_PATH, self._history)
            r.start(now)
        elif not 0 <= time.ticks_diff(now, r.last) <= CHEER.BACK_MS and not (
            0 <= time.ticks_diff(now, r.asked) < r.expire
        ):
            # on screen again with the read long gone stale: dropped, and asked again
            r.drop()
            self.reader = None
            return
        else:
            r.step(now)
        if not r.busy:
            # read, or failed (and said so): the service carries on alone
            self.reader = None
            self.due = False

    def add(self, name, hexrgb):
        # a colour from the service or another plugin's read, with no entry_id
        rgb = vivid(name, hexrgb)
        if rgb is None:
            return
        text = label(name, hexrgb)
        if self.history and self.history[0] == (rgb, text):
            return  # on top already, from ThingSpeak
        self.fresh = bool(self.history)
        self.history.insert(0, (rgb, text))
        del self.history[KEEP:]
        self.serial += 1
        # the next ThingSpeak read takes the history afresh, so nothing shows twice
        self.last_id = 0
        self.loaded = False
        self.cheer.path = FIRST_PATH

    def _parse(self, api):
        # a feeds.json reply to cheer.py's own read
        return self._read(api.to_json()["feeds"])

    def _history(self, api):
        # the reply to the one read made while the service is up: the history afresh, with
        # the service's colour kept on top if it is newer than ThingSpeak's newest entry
        feeds = api.to_json()["feeds"]
        c = self.cheer
        was = self.history[0][0] if self.history else None
        self.last_id = 0
        self.loaded = False
        got = self._read(feeds)
        if c.live and self.history:
            rgb = vivid(c.name, c.hex)
            if rgb is not None and rgb != self.history[0][0] and self.newer(feeds[-1]):
                self.history.insert(0, (rgb, label(c.name, c.hex)))
                del self.history[KEEP:]
                self.serial += 1
                self.last_id = 0  # not on ThingSpeak yet: its next read, if any, afresh
                self.loaded = False
                c.path = FIRST_PATH
        self.fresh = was is not None and bool(self.history) and self.history[0][0] != was
        return got

    def newer(self, entry):
        # the service heard its colour after ThingSpeak's newest entry was made; when the
        # clock can't tell, the service is taken as newer
        age = entry_age(entry)
        at = self.cheer.at
        if age is None or at is None:
            return True
        return time.ticks_diff(time.ticks_ms(), at) < age * 1000

    def _read(self, feeds):
        # new entries go on the history; returns the newest for cheer.py
        newest = feeds[-1]
        self.parsed = True
        afresh = self.last_id == 0
        new = []
        for f in feeds:  # oldest first
            eid = f.get("entry_id") or 0
            name = (f.get("field1") or "").strip().lower()
            hexrgb = f.get("field2") or ""
            rgb = vivid(name, hexrgb)
            if rgb is None or eid <= self.last_id:
                continue
            new.append((eid, rgb, label(name, hexrgb)))
        if new:
            if self.loaded and len(new) >= LATER and new[0][0] > self.last_id + 1:
                # more came in than this read asked for: read the history again next time
                self.loaded = False
            else:
                self.loaded = True
            # only the newest is announced; on the first reading nothing is news
            was = self.history[0][0] if self.history else None
            if afresh:
                self.history = []
                self.due = False
            self.last_id = new[-1][0]
            for _eid, rgb, text in new:
                self.history.insert(0, (rgb, text))
            del self.history[KEEP:]
            self.fresh = was is not None and (not afresh or self.history[0][0] != was)
            self.serial += 1
        self.cheer.path = LATER_PATH if self.loaded else FIRST_PATH
        return newest.get("field2"), newest.get("field1")


FEED = None


def get():
    global FEED
    if FEED is None:
        FEED = Feed()
    return FEED
