# Advent Calendar: the big buffers, and reading the SD card a little at a time.
#
# This module is imported once and stays imported when the settings page re-imports the
# plugin, so its buffers are allocated once (the heap is slow PSRAM: 64 kB takes ~10 ms)
# and what it has read (thumbnails, the film in memory, the tour's place) is kept.
import os
import time

import machine

DIR = "/sd/advent_calendar"
FILM_MAX = 232 * 1024  # the biggest film that fits: tools/pack.py keeps them under 224 kB
ART_MAX = 32 * 1024  # the biggest calendar picture
# bytes a read. Measured on the board: a read costs ~2.4 ms plus 3.6 us a byte at 8 MHz
# (2 kB: 10 ms on average, 14 at worst), or 10 us a byte at main.py's speed (512 B: 8 ms, 15 at
# worst). One read a frame keeps a frame's wait for the card under 15 ms
PIECE = 512

film = bytearray(FILM_MAX)
film_mv = memoryview(film)
art = bytearray(ART_MAX)
art_mv = memoryview(art)
small = bytearray(2048)  # a thumbnail file
small_mv = memoryview(small)
cal = image(128, 128)  # the calendar as it stands today, doors and all
work = image(128, 128)  # where the next one is built, so the old one shows till it's ready
patch = image(32, 32)  # what today's door looked like shut, while it's drawn open
patch_at = None  # where that goes back: x, y, w, h
still = image(128, 128)  # a frame of the film, to grow out of the door or shrink back in
thumbs = {}  # door: its thumbnail as an image, or None if it has none
tour_at = 0  # the tour's place, kept across visits
ready = False  # cal holds a finished calendar
built_for = None  # the doors open in cal: 1 to built_for
film_door = 0  # the film in film: its door, and what's known of it
film_failed = False
film_frames = 0  # frames that fit in memory
film_starts = ()  # where each frame starts in film (one more for the end)
film_fps = 12
film_got = 0  # bytes of it read so far

# main.py runs the card's bus at about 1.3 MHz, some 75 kB a second. Video Player showed
# this card is happy at 8 MHz (over 200 kB a second), so the bus is set to that, as
# Video Player does; a card that can't keep up goes back to how it was
FAST_BAUD = 8_000_000
SLOW_BAUD = 1_320_000


def card_speed(baud):
    pin = machine.Pin
    machine.SPI(0, baudrate=baud, polarity=0, phase=0, sck=pin.board.SD_SCLK, mosi=pin.board.SD_CMD,
                miso=pin.board.SD_SD0)


have_card = False
films_found = ()
try:
    have_card = "sd" in os.listdir("/")
except OSError:
    pass
if have_card:
    try:
        card_speed(FAST_BAUD)
        os.statvfs("/sd")
        os.listdir("/sd")
        PIECE = 2048
    except (OSError, AttributeError, ValueError):
        try:
            card_speed(SLOW_BAUD)
        except (OSError, AttributeError, ValueError):
            pass
    try:
        films_found = tuple(sorted(int(n[3:5]) for n in os.listdir(DIR)
                                   if n.startswith("day") and n.endswith(".clip") and n[3:5].isdigit()))
    except OSError:
        pass


class Reader:
    """Reads one file from the card into a buffer, PIECE bytes at a time, for as long as
    each frame can spare. A file that can't be read just ends with failed set."""

    def __init__(self):
        self.f = None
        self.path = None
        self.done = False
        self.failed = False
        self.got = 0
        self.want = 0

    def start(self, path, mv, want=None):
        self.stop()
        self.path = path
        self.mv = mv
        self.got = 0
        self.want = len(mv) if want is None else min(want, len(mv))
        self.done = False
        self.failed = False
        self.slow = 0  # the slowest read so far, in us
        try:
            self.f = open(path, "rb")
        except OSError:
            self.failed = True
            self.done = True

    def stop(self):
        if self.f is not None:
            try:
                self.f.close()
            except OSError:
                pass
        self.f = None

    def step(self, budget_us, piece=None):
        # reads until the next read might take it past budget_us; True once finished. piece:
        # the most to read at a time (less than PIECE keeps a busy frame short)
        if self.done:
            return True
        start = time.ticks_us()
        first = True
        piece = min(piece or PIECE, PIECE)
        try:
            while self.got < self.want:
                if not first and time.ticks_diff(time.ticks_us(), start) + self.slow > budget_us:
                    return False
                first = False
                t = time.ticks_us()
                n = self.f.readinto(self.mv[self.got:min(self.got + piece, self.want)])
                took = time.ticks_diff(time.ticks_us(), t)
                # the slowest read lately, so one slow read now and then doesn't stick
                self.slow = took if took > self.slow else (self.slow * 15 + took) >> 4
                if not n:
                    break  # the end of the file
                self.got += n
        except OSError as e:
            print("advent_calendar: reading", self.path, repr(e))
            self.failed = True
        self.stop()
        self.done = True
        return True


reader = Reader()
