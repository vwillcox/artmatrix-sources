# On the Art Matrix (through tools/am_run.sh, which mounts the sound folder at /remote):
# find the Tiny FX on the Qw/ST bus and drive it through artsound for 6 seconds, timing
# update(), then stop sending and check it fades out by itself.
import sys
import time

sys.path.insert(0, "/remote")
from machine import I2C, Pin

i2c = I2C(1, sda=Pin(14), scl=Pin(15), freq=400_000)
print("Qw/ST bus:", [hex(a) for a in i2c.scan()])

import artsound

s = artsound.Sound("quiet")
t0 = time.ticks_ms()
calls = total = worst = 0
beeped = False
while True:
    el = time.ticks_diff(time.ticks_ms(), t0)
    if el > 6000:
        break
    s.bed(0, "t_noise", 0.6 if el < 4000 else 0.25, 800)
    if el > 2000 and not beeped:
        s.play("t_beep", 0.8)
        s.play("t_beep", 0.8, 250)
        beeped = True
    u = time.ticks_us()
    s.update()
    d = time.ticks_diff(time.ticks_us(), u)
    calls += 1
    total += d
    worst = max(worst, d)
    time.sleep_ms(25)
print("present", s.present, "update() calls", calls, "mean %d us worst %d us" % (total // calls, worst))
if s.present:
    flags, volts, free, err, bank = s.status()
    print("status: flags", flags, "supply %.2f V" % volts, "free", free, "kB", "error", err, "bank", bank)
    time.sleep(3)
    flags, volts, free, err, bank = s.status()
    print("3 s after the cues stopped: flags", flags, "(1 = still playing)")
