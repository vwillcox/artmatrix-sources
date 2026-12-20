# Mounts the SD card at /sd the way main.py does (an mpremote session's soft reset unmounts
# it), and makes /sd/advent_calendar. Run before an "fs cp" in the same mpremote session.
import os

import machine
import sdcard
from machine import Pin

try:
    os.stat("/sd")
except OSError:
    for _ in range(3):
        try:
            spi = machine.SPI(0, baudrate=1_000_000, polarity=0, phase=0, sck=Pin.board.SD_SCLK, mosi=Pin.board.SD_CMD,
                              miso=Pin.board.SD_SD0)
            os.mount(sdcard.SDCard(spi, Pin(Pin.board.SD_CS, Pin.OUT, value=1)), "/sd")
            break
        except OSError as e:
            print("sd mount:", repr(e))
try:
    os.mkdir("/sd/advent_calendar")
except OSError:
    pass
