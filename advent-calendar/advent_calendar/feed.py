# Advent Calendar: the CheerLights colour, for the fairy lights and today's door, when the
# setting asks for it. cheer.py, the helper every CheerLights plugin carries, gets it: from the
# custom firmware's CheerLights service the moment it changes, or else from ThingSpeak channel
# 1417 over plain HTTP every 15 s while the plugin is on screen. Kept in this module, so the
# colour survives the settings page re-importing the plugin.
CHEER = __import__(__name__.rsplit("/", 1)[0] + "/cheer")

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
        self.cheer = CHEER.Cheer("advent_calendar")
        self.calm = False  # a natural pause: a read may start
        self.seen = 0  # cheer's serial last looked at
        self.rgb = None  # the colour, once read
        self.name = ""
        self.serial = 0  # goes up when the colour changes

    def ask(self):
        # a read may start at the next update(). The first one can stall for a moment (the
        # name lookup), so the plugin calls this only at a natural pause
        self.calm = True

    def update(self):
        # call every frame the plugin is on screen: cheap unless there's news
        c = self.cheer
        c.update(self.calm)
        self.calm = False
        if c.serial != self.seen:
            self.seen = c.serial
            rgb = vivid(c.name, c.hex)
            if rgb is not None and rgb != self.rgb:
                self.rgb = rgb
                self.name = c.name or ""
                self.serial += 1


FEED = None


def get():
    global FEED
    if FEED is None:
        FEED = Feed()
    return FEED
