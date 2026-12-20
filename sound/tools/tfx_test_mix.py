# On the Tiny FX (run with mpremote): drive soundbox.Box straight from here, no I2C,
# and time the mixer. Quiet: master 90/255. 6 seconds:
#   0 s  bed t_noise fades in over 0.5 s
#   1 s  beep, 2 s beep after a 300 ms delay, 3 s three beeps at once
#   4 s  the bed fades out over 1 s
import gc
import time

import soundbox

gc.collect()
before = gc.mem_free()
b = soundbox.Box()
gc.collect()
print("Box took", before - gc.mem_free(), "bytes; free", gc.mem_free())
b.read_supply()
print("supply %.2f V, master %d" % (b.volts, b.master))
b.handle(0x43, b"v 90\nb 0 t_noise 160 500")
plan = [(1000, b"p t_beep 200"), (2000, b"p t_beep 200 300"),
        (3000, b"p t_beep 120\np t_beep 120 80\np t_beep 120 160"), (4000, b"b 0 - 0 1000")]
t0 = time.ticks_ms()
mixes = worst = total = 0
peak_voices = 0
state = b.state
while True:
    el = time.ticks_diff(time.ticks_ms(), t0)
    if el > 6000:
        break
    if plan and el >= plan[0][0]:
        b.handle(0x43, plan.pop(0)[1])
    b.cue_at = time.ticks_ms()  # this test is the cue source
    if b.i2s and state[1]:
        u = time.ticks_us()
        b.mix()
        d = time.ticks_diff(time.ticks_us(), u)
        mixes += 1
        total += d
        worst = max(worst, d)
        peak_voices = max(peak_voices, len(b.playing))
    else:
        time.sleep_ms(1)
print("mixed", mixes, "frames (%.1f s of sound)" % (mixes * soundbox.FRAME / soundbox.RATE),
      "mean %d us, worst %d us, frame lasts %d us" % (total // max(1, mixes), worst,
                                                       soundbox.FRAME * 1000000 // soundbox.RATE))
print("peak voices", peak_voices, "error", b.error, "flags", b.flags)
b.deinit()
