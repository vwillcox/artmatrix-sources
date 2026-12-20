# Checks the films on the SD card and plays them from it, from a host mount: nothing is
# written to the board's storage. Run with mpremote mount of this folder:
#   exec "exec(open('/remote/cap/films_test.py').read())"
# 1. mounts the card as main.py does, 2. SHA-256 of each film on the card, 3. imports the
# plugin from the mount (which raises the card's bus to 8 MHz), 4. runs the plugin at
# several moments of December and the night, timing every frame and every load
import os, sys, time, gc
import hashlib, binascii
import machine, sdcard
from machine import Pin

try:
    os.stat("/sd")
except OSError:
    spi = machine.SPI(0, baudrate=1_000_000, polarity=0, phase=0, sck=Pin.board.SD_SCLK, mosi=Pin.board.SD_CMD,
                      miso=Pin.board.SD_SD0)
    os.mount(sdcard.SDCard(spi, Pin(Pin.board.SD_CS, Pin.OUT, value=1)), "/sd")

sys.path.append("/")
import plugin_config as pc
_real = pc.plugin_config
def forced(name, defaults):
    if name == "santa_tracker":
        return dict(defaults, lat=51.9, lng=0.9, show="live")
    return _real(name, defaults)
pc.plugin_config = forced
try:
    FROM
except NameError:
    FROM = "/remote/santa_tracker"  # or "/lib/plugins/santa_tracker" for the copy on flash
try:
    SKIP_FLASH
except NameError:
    SKIP_FLASH = False
t = time.ticks_ms()
m = __import__(FROM)
print("imported", FROM)
print("import ms", time.ticks_diff(time.ticks_ms(), t), "| PIECE", m.PIECE, "|", m.film_note)

D = "/sd/santa_tracker/clips"
buf = bytearray(4096)
mv = memoryview(buf)
t = time.ticks_ms()
HASH = False  # True to check the card's films (done once: they matched)
for n in sorted(os.listdir(D)) if HASH else ():
    h = hashlib.sha256()
    size = 0
    with open(D + "/" + n, "rb") as f:
        while True:
            k = f.readinto(buf)
            if not k:
                break
            h.update(mv[:k])
            size += k
    print("SHA", binascii.hexlify(h.digest()).decode(), n, size)
print("hashing ms", time.ticks_diff(time.ticks_ms(), t))
gc.collect()
print("heap free", gc.mem_free())

def at(*d): return time.mktime(d + (0, 0))
go = m.takeoff_of(2026)
home = go + m.home_after
SEGMENTS = (
    # name, clock at the start, seconds, then a pause (off screen) and more seconds.
    # flash- ones play the plugin's own copies, for comparison
    ("flash-advent19", at(2026, 12, 19, 9, 0, 0), 8, 0),
    ("flash-globe", at(2026, 12, 24, 15, 0, 30), 10, 0),
    ("advent1", at(2026, 12, 1, 9, 0, 0), 12, 0),
    ("advent19", at(2026, 12, 19, 9, 0, 0), 14, 6),
    ("eve-takeoff", go - 20, 34, 0),
    ("flight-globe", at(2026, 12, 24, 15, 0, 30), 30, 6),
    ("flight-long", at(2026, 12, 24, 15, 0, 30), 50, 0),
    ("visit", home - 4, 18, 0),
)
try:
    ONLY
    SEGMENTS = [g for g in SEGMENTS if g[0] in ONLY]
except NameError:
    pass
card = m.on_card
for name, when, secs, more in SEGMENTS:
    flash = name.startswith("flash")
    if flash and SKIP_FLASH:
        continue
    if flash != (not m.on_card):
        m.keep_films(())
        m.playlist_key = None
        m.on_card = set() if flash else card
    start_ms = time.ticks_ms()
    m.clock = lambda when=when, s=start_ms: when + time.ticks_diff(time.ticks_ms(), s) // 1000
    m.slowest_read = 0
    times = []
    seen = {}
    def run(secs):
        end = time.ticks_add(time.ticks_ms(), secs * 1000)
        while time.ticks_diff(end, time.ticks_ms()) > 0:
            a = time.ticks_us()
            m.update()
            took = time.ticks_diff(time.ticks_us(), a)
            times.append(took)
            if took > 60000:
                lo = m.loading
                print("  slow frame %.0f ms at %d ms: key %s, loading %s %s, zoom %s" % (took / 1000, time.ticks_diff(time.ticks_ms(), start_ms),
                      m.playlist_key, lo and lo.name, lo and lo.count, m.zoom))
            now = time.ticks_diff(time.ticks_ms(), start_ms)
            for c in list(m.films.values()) + [m.globe]:
                if c is None or c.chunks is None:
                    continue
                s = seen.setdefault(c.name, [c.count, None, None, None])
                if s[1] is None and c.count:
                    s[1] = now
                if s[2] is None and c.loaded:
                    s[2] = now
            time.sleep_ms(4)  # the host's share of a frame
    run(secs)
    if more:
        # off screen for a while (another plugin's turn), then back: nothing re-read
        held = dict(m.films)
        time.sleep(3)
        run(more)
        print("  back after a pause: same films in memory, none read again:", all(m.films.get(k) is c for k, c in held.items()))
    times.sort()
    k = len(times)
    print("%s: %d frames, mean %.1f ms, 95%% %.1f, worst %.1f, slowest card read %.1f ms" % (
        name, k, sum(times) / k / 1000, times[int(k * .95)] / 1000, times[-1] / 1000, m.slowest_read / 1000))
    print("  films (start count, first frame ms, all in ms):", seen, "| key", m.playlist_key,
          "| in RAM", {c: "%d/%d" % (v.count, v.frames) for c, v in m.films.items() if v.chunks is not None},
          "globe", None if m.globe is None or m.globe.chunks is None else "%d/%d" % (m.globe.count, m.globe.frames))
gc.collect()
print("heap free at end", gc.mem_free())
