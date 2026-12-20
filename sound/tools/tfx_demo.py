# On the Tiny FX (mpremote run): a short tour of the bank, played straight from here with
# no Art Matrix, timing the mixer. Master at 100/255, the "normal" level.
#   0-7 s   the beach: sea bed, two waves with their backwash, a gull
#   7-14 s  a storm: heavy rain, strong wind, a near clap, a far rumble
#   14-22 s the reef: water, shrimp, fish, bubbles, a dolphin, a whale
import time

import soundbox

b = soundbox.Box()
b.read_supply()
print("supply %.2f V" % b.volts)
plan = [
    (0, b"v 100\nb 0 s_sea 140 800\np s_wave2 150 600\np s_wash 70 2200"),
    (2500, b"p s_gull2 110 0"),
    (3600, b"p s_wave3 170 300\np s_wash 90 2000"),
    (7000, b"b 0 w_rain3 150 1500\nb 1 w_wind2 120 1500"),
    (8500, b"p w_thunder1 190 300"),
    (11000, b"p w_thunder3 130 0"),
    (14000, b"b 0 r_bed 130 1500\nb 1 r_shrimp 160 1500"),
    (15000, b"p r_fish1 90 0\np r_bubble2 80 900"),
    (16500, b"p r_dolphin1 110 0"),
    (18000, b"p r_whale1 80 0\np r_fish2 80 1500"),
    (21000, b"b 0 - 0 1500\nb 1 - 0 1500"),
]
t0 = time.ticks_ms()
mixes = worst = total = peak = 0
state = b.state
while True:
    el = time.ticks_diff(time.ticks_ms(), t0)
    if el > 23500:
        break
    if plan and el >= plan[0][0]:
        b.handle(0x43, plan.pop(0)[1])
    b.cue_at = time.ticks_ms()
    if b.i2s and state[1]:
        u = time.ticks_us()
        b.mix()
        d = time.ticks_diff(time.ticks_us(), u)
        mixes += 1
        total += d
        worst = max(worst, d)
        peak = max(peak, len(b.playing))
    else:
        time.sleep_ms(1)
print("mixed %d frames, mean %d us, worst %d us (a frame lasts 23220 us), most voices %d, error %d, flags %d"
      % (mixes, total // max(1, mixes), worst, peak, b.error, b.flags))
b.deinit()
