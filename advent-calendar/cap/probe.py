# Times the calls the Advent Calendar needs on the board. Reads only: the SD card is
# mounted the way main.py does it, nothing is written to the board or the card.
import os
import time

import machine
from machine import Pin


def timed(label, job, times=1):
    start = time.ticks_us()
    try:
        for _ in range(times):
            job()
        print(label, "ok %.0f us" % (time.ticks_diff(time.ticks_us(), start) / times))
    except Exception as error:
        print(label, "FAILED", repr(error))


# pixel byte order
pic = image(4, 4)
pic.pen = color.rgb(255, 0, 0)
pic.clear()
print("red pixel bytes", bytes(memoryview(pic)[0:4]))

jpeg = open("/remote/cap/test.jpg", "rb").read()
src = image(128, 128)
timed("load_into 128 jpeg", lambda: src.load_into(jpeg), 5)
timed("scaled blit 128->128", lambda: screen.blit(src, rect(0, 0, 128, 128), rect(0, 0, 128, 128)), 10)
timed("scaled blit 64->128", lambda: screen.blit(src, rect(32, 32, 64, 64), rect(0, 0, 128, 128)), 10)
timed("scaled blit 24->128", lambda: screen.blit(src, rect(50, 50, 24, 24), rect(0, 0, 128, 128)), 10)
timed("scaled blit 128->90", lambda: screen.blit(src, rect(0, 0, 128, 128), rect(19, 19, 90, 90)), 10)
timed("squash blit 20->9 wide", lambda: screen.blit(src, rect(50, 50, 20, 20), rect(40, 20, 45, 100)), 10)
def copy():
    memoryview(screen)[:] = memoryview(src)


timed("copy screen", copy, 10)
buf = bytearray(160 * 1024)
timed("bytearray 64k", lambda: bytearray(65536), 2)

# the card, as main.py mounts it
print("root has", os.listdir("/"))
for attempt in range(3):
  if "sd" in os.listdir("/"):
    break
  try:
    import sdcard
    spi = machine.SPI(0, baudrate=1_000_000, polarity=0, phase=0,
                      sck=Pin.board.SD_SCLK, mosi=Pin.board.SD_CMD, miso=Pin.board.SD_SD0)
    sd = sdcard.SDCard(spi, Pin(Pin.board.SD_CS, Pin.OUT, value=1))
    os.mount(sd, "/sd")
    print("sd mounted")
  except Exception as e:
    print("no sd:", repr(e))
    time.sleep_ms(200)

big = None
for top in ["/sd"] + ["/sd/" + d for d in os.listdir("/sd")]:
    try:
        names = os.listdir(top)
    except OSError:
        continue
    for name in names:
        try:
            st = os.stat(top + "/" + name)
            if st[0] & 0x8000 and st[6] > 100000 and (big is None or st[6] < big[1]):
                big = (top[4:] + "/" + name if top != "/sd" else name, st[6])
        except OSError:
            pass
print("test file", big)
mv = memoryview(buf)


def read_test(label, chunk, total=65536):
    f = open("/sd/" + big[0], "rb")
    worst = 0
    start = time.ticks_us()
    at = 0
    while at < total:
        t = time.ticks_us()
        f.readinto(mv[at:at + chunk])
        worst = max(worst, time.ticks_diff(time.ticks_us(), t))
        at += chunk
    spent = time.ticks_diff(time.ticks_us(), start)
    f.close()
    print("%s chunk %d: %.0f kB/s, worst read %d us" % (label, chunk, total / 1024 / (spent / 1e6), worst))


if big:
    read_test("slow", 512)
    read_test("slow", 2048)
    machine.SPI(0, baudrate=8_000_000, polarity=0, phase=0, sck=Pin.board.SD_SCLK, mosi=Pin.board.SD_CMD, miso=Pin.board.SD_SD0)
    read_test("8MHz", 512)
    read_test("8MHz", 2048)
    read_test("8MHz", 4096)
print("PROBE DONE")
