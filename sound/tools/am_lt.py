# On the Art Matrix (tools/am_run.sh, from RAM): time the installed Luminous Tide's frames,
# then a CheerLights colour change (the light table eased over six rebuilds). Writes nothing.
import builtins
import gc
import time

builtins.screen = bytearray(128 * 128 * 4)
gc.collect()
free0 = gc.mem_free()
t0 = time.ticks_ms()
p = __import__("/lib/plugins/luminous_tide")
print("import %d ms, heap used %d kB, sound %s" % (time.ticks_diff(time.ticks_ms(), t0), (free0 - gc.mem_free()) // 1024, p.snd is not None))


def run(ms, label):
    end = time.ticks_add(time.ticks_ms(), ms)
    n = total = worst = 0
    while time.ticks_diff(end, time.ticks_ms()) > 0:
        a = time.ticks_us()
        p.update()
        d = time.ticks_diff(time.ticks_us(), a)
        if d > 1500:  # a frame it drew (it paces itself to 20 a second)
            n += 1
            total += d
            worst = max(worst, d)
        time.sleep_ms(5)
    print("%s: %d frames drawn, mean %.1f ms, worst %.1f ms (a frame is due every 50 ms)" % (label, n, total / 1000 / max(n, 1), worst / 1000))


run(8000, "settling")
run(15000, "running")
# as with the CheerLights setting on (it is off by default, and read at import)
p.STILL_WATER = p.words(128 * 16)
p.BASE_WATER = p.seawater(p.STILL_WATER)
p.cheer_seen(0xFF2000)
run(3000, "CheerLights change to red")
print("light now", hex(p.cheer_rgb or 0))
run(8000, "red light")
