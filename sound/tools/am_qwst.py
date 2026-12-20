# On the Art Matrix (tools/am_run.sh, from RAM): with the Tiny FX powered by the Qw/ST
# cable alone, read its status, play the beach for 7 seconds at the "normal" level
# (including s_gull4, which came across from the SD card), then stop and check it fades.
import struct
import time

from machine import I2C, Pin

ADDRESS = 0x2A
i2c = I2C(1, sda=Pin(14), scl=Pin(15), freq=400_000)
print("Qw/ST bus:", [hex(a) for a in i2c.scan()])
head = bytearray(16)
one = bytearray(1)


def status():
    i2c.readfrom_mem_into(ADDRESS, 0, head, addrsize=16)
    return dict(id=hex(head[0]), version=head[1], flags=head[3], volts=head[4] / 20,
                free_kb=head[5] | head[6] << 8, error=head[7], bank=hex(struct.unpack_from("<I", head, 8)[0]))


s = status()
print("status:", s)
seq = (head[2] + 1) & 0xFF


def cue(text):
    global seq
    body = text.encode()
    i2c.writeto_mem(ADDRESS, 0x40, bytes((seq, 0x43, len(body) & 0xFF, len(body) >> 8)) + body, addrsize=16)
    t = time.ticks_ms()
    while time.ticks_diff(time.ticks_ms(), t) < 300:
        i2c.readfrom_mem_into(ADDRESS, 2, one, addrsize=16)
        if one[0] == seq:
            break
    seq = (seq + 1) & 0xFF


cue("v 100\nb 0 s_sea 140 800\np s_wave2 150 600\np s_wash 70 2200\np s_gull4 110 2500\np s_wave3 170 4300")
t0 = time.ticks_ms()
low = 99
while time.ticks_diff(time.ticks_ms(), t0) < 7000:
    time.sleep_ms(400)
    cue("k")
    s = status()
    low = min(low, s["volts"])
    el = time.ticks_diff(time.ticks_ms(), t0)
    if el % 2000 < 400:
        print("%4.1f s  volts %.2f  flags %d  error %d" % (el / 1000, s["volts"], s["flags"], s["error"]))
print("lowest supply seen while playing: %.2f V" % low)
time.sleep_ms(3500)
s = status()
print("3.5 s after the cues stopped: flags %d (1 = still playing, 4 = volume capped)" % s["flags"])
