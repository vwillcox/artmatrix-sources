# Two quiet beeps (440 Hz then 660 Hz, 0.4 s each) through the Tiny FX speaker,
# to check the amp and speaker work. Blocking I2S writes, nothing saved.
import math
import time

from machine import I2S, Pin

RATE = 22050
amp = Pin(21, Pin.OUT)
out = I2S(0, sck=Pin(19), ws=Pin(20), sd=Pin(18), mode=I2S.TX, bits=16, format=I2S.MONO,
          rate=RATE, ibuf=8192)


def tone(freq, seconds, level=0.08):
    n = int(RATE / freq) * 8  # whole cycles, so the buffer loops cleanly
    buf = bytearray(n * 2)
    for i in range(n):
        v = int(32767 * level * math.sin(2 * math.pi * freq * i / RATE))
        buf[2 * i] = v & 0xFF
        buf[2 * i + 1] = (v >> 8) & 0xFF
    end = time.ticks_add(time.ticks_ms(), int(seconds * 1000))
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        out.write(buf)


amp.on()
silence = bytearray(2048)
out.write(silence)
tone(440, 0.4)
out.write(silence)
tone(660, 0.4)
for _ in range(4):
    out.write(silence)
time.sleep_ms(200)
amp.off()
out.deinit()
print("beeped")
