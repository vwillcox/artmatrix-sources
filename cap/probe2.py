# Times the ways a sprite can be drawn. Draws only into memory and the screen:
# nothing is written to the board's storage.
import time


def timed(label, job, times=200):
    job()
    start = time.ticks_us()
    for _ in range(times):
        job()
    print(label, time.ticks_diff(time.ticks_us(), start) / times, "us")


def nothing():
    pass


timed("python call, nothing", nothing)

small = image(12, 8)
small.pen = color.rgb(255, 120, 60, 255)
small.clear()
mid = image(32, 32)
mid.pen = color.rgb(255, 120, 60, 200)
mid.clear()
sheet = image(256, 256)
sheet.pen = color.rgb(255, 120, 60, 255)
sheet.clear()

timed("12x8 image at x, y", lambda: screen.blit(small, 40, 40))
timed("12x8 image at float x, y", lambda: screen.blit(small, 40.3, 40.6))
p = vec2(40, 40)
timed("12x8 image at vec2", lambda: screen.blit(small, p))
timed("32x32 image at x, y", lambda: screen.blit(mid, 40, 40))
s12 = rect(32, 64, 12, 8)
d12 = rect(40, 40, 12, 8)
timed("12x8 cell, both rects prebuilt", lambda: screen.blit(sheet, s12, d12))
timed("12x8 cell, dst rect built", lambda: screen.blit(sheet, s12, rect(40, 40, 12, 8)))
s32 = rect(32, 64, 32, 32)
d32 = rect(40, 40, 32, 32)
timed("32x32 cell, both rects prebuilt", lambda: screen.blit(sheet, s32, d32))
timed("rect() build", lambda: rect(40, 40, 12, 8))


def half():
    screen.alpha = 128
    screen.blit(mid, 40, 40)
    screen.alpha = 255


timed("32x32 image half alpha", half)

full = image(128, 128)
full.pen = color.rgb(10, 60, 120)
full.clear()


def copy_screen():
    memoryview(screen)[:] = memoryview(full)


timed("copy whole screen", copy_screen, 20)
timed("blit whole screen", lambda: screen.blit(full, 0, 0), 20)

strip = image(128, 40)
strip.pen = color.rgb(255, 255, 255, 40)
strip.clear()
timed("blit 128x40 translucent", lambda: screen.blit(strip, 0, 88), 50)

# a sheet cut into its own pictures, for the plain x, y blit
try:
    parts = sheet.spritesheet(32, 32)
    print("spritesheet gives", type(parts), len(parts) if hasattr(parts, "__len__") else "")
except Exception as e:
    print("spritesheet(32, 32) FAILED", repr(e))

# can a blit mirror? a destination rect with a negative width
arrow = image(8, 4)
mv = memoryview(arrow)
for i in range(0, len(mv), 4):
    x = (i // 4) % 8
    mv[i] = 255 if x < 4 else 0
    mv[i + 1] = 0
    mv[i + 2] = 255 if x >= 4 else 0
    mv[i + 3] = 255
screen.pen = color.rgb(0, 0, 0)
screen.clear()
try:
    screen.blit(arrow, rect(0, 0, 8, 4), rect(18, 10, -8, 4))
    row = bytes(memoryview(screen)[(10 * 128 + 10) * 4:(10 * 128 + 18) * 4])
    print("mirrored row", [row[i:i + 3] for i in range(0, 32, 4)])
except Exception as e:
    print("mirror FAILED", repr(e))
