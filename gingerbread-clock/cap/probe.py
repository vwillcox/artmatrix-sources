# Reads only: the board's storage block size and free space, whether the SD card is in
# (mounted the way main.py does), and what plugins are installed. Writes nothing.
#     board_run.sh cap/probe.py
import os
import machine
from machine import Pin

st = os.statvfs("/")
print("flash block", st[1], "bytes, free kB", st[1] * st[3] // 1024)
try:
    import sdcard
    spi = machine.SPI(0, baudrate=1_000_000, polarity=0, phase=0,
                      sck=Pin.board.SD_SCLK, mosi=Pin.board.SD_CMD, miso=Pin.board.SD_SD0)
    sd = sdcard.SDCard(spi, Pin(Pin.board.SD_CS, Pin.OUT, value=1))
    os.mount(sd, "/sd")
    st = os.statvfs("/sd")
    print("sd free kB", st[1] * st[3] // 1024)
except Exception as e:
    print("no sd:", repr(e))
print("plugins:", sorted(os.listdir("/lib/plugins")))
