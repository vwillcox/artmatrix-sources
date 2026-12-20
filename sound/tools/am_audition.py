# On the Art Matrix (tools/am_run.sh, from RAM): play loops on the Tiny FX one after
# another for a listening test, SECONDS each, with a short gap. Edit BEDS to choose.
import time

from machine import I2C, Pin

BEDS = ["t_reef", "t_bedS", "r_bed", "t_chorus"]
SECONDS = 12
ADDRESS = 0x2A
i2c = I2C(1, sda=Pin(14), scl=Pin(15), freq=400_000)
head = bytearray(16)
one = bytearray(1)
i2c.readfrom_mem_into(ADDRESS, 0, head, addrsize=16)
seq = (head[2] + 1) & 0xFF
print("Tiny FX flags", head[3], "supply %.2f V" % (head[4] / 20))


def cue(text):
    global seq
    body = text.encode()
    i2c.writeto_mem(ADDRESS, 0x40, bytes((seq, 0x43, len(body) & 0xFF, len(body) >> 8)) + body, addrsize=16)
    t = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t) < 300:
        try:
            i2c.readfrom_mem_into(ADDRESS, 2, one, addrsize=16)
        except OSError:
            continue
        if one[0] == seq:
            break
    seq = (seq + 1) & 0xFF


def hold(ms):
    end = time.ticks_add(time.ticks_ms(), ms)
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        time.sleep_ms(400)
        cue("k")


cue("v 100")
for n, name in enumerate(BEDS, 1):
    print("%d. %s" % (n, name))
    cue("b 0 %s 170 800" % name)
    hold(SECONDS * 1000)
    cue("b 0 - 0 800")
    hold(1500)
i2c.readfrom_mem_into(ADDRESS, 0, head, addrsize=16)
print("done, flags", head[3], "(8 = a sound was missing)")
