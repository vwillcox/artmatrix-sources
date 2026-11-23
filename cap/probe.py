# Checks the drawing calls the reef plugin needs, and times them. Draws only into
# pictures in memory and the screen: nothing is written to the board's storage.
import time
import micropython


def timed(label, job, times=1):
    start = time.ticks_us()
    try:
        for _ in range(times):
            result = job()
        spent = time.ticks_diff(time.ticks_us(), start) / times
        print(label, "ok", spent, "us", result if result is not None else "")
    except Exception as error:
        print(label, "FAILED", repr(error))


# how a png's pixels sit in memory: byte order, and whether colour is premultiplied
data = open("/remote/cap/test.png", "rb").read()
print("png file bytes", len(data))
try:
    test = image.load(data)
    print("image.load(bytes) ok")
except Exception as e:
    print("image.load(bytes) FAILED", repr(e))
    test = image(64, 64)
    test.load_into(data)
    print("load_into png ok")
print("png size", test.width, test.height)
view = memoryview(test)
print("png bytes per row", len(view) // test.height)
print("px0 red 255", bytes(view[0:4]))
print("px1 green a128", bytes(view[4:8]))
print("px2 blue a0", bytes(view[8:12]))
print("px3 (200,100,50) a64", bytes(view[12:16]))

# a new picture starts as what?
fresh = image(4, 4)
print("fresh image bytes", bytes(memoryview(fresh)[0:8]))

# blit at half alpha onto a clear picture, and onto an opaque one
dst = image(4, 4)
dst.alpha = 128
dst.blit(test, rect(8, 8, 4, 4), rect(0, 0, 4, 4))
print("half alpha onto clear", bytes(memoryview(dst)[0:4]))
dst2 = image(4, 4)
dst2.pen = color.rgb(255, 0, 0)
dst2.clear()
dst2.alpha = 128
dst2.blit(test, rect(8, 8, 4, 4), rect(0, 0, 4, 4))
print("half alpha onto red", bytes(memoryview(dst2)[0:4]))
# a semi-transparent png pixel onto opaque red
dst3 = image(4, 4)
dst3.pen = color.rgb(255, 0, 0)
dst3.clear()
dst3.blit(test, rect(0, 0, 4, 1), rect(0, 0, 4, 1))
print("png row onto red", bytes(memoryview(dst3)[0:16]))
# blit with plain x, y
dst4 = image(64, 64)
timed("blit x y", lambda: dst4.blit(test, 0, 0))
print("dst4 px", bytes(memoryview(dst4)[8 * 256 + 32:8 * 256 + 36]))

# writing bytes straight into a picture, then drawing it
made = image(8, 8)
mv = memoryview(made)
for i in range(0, len(mv), 4):
    mv[i] = 255
    mv[i + 1] = 200
    mv[i + 2] = 0
    mv[i + 3] = 255
screen.pen = color.rgb(0, 0, 40)
screen.clear()
screen.blit(made, 2, 2)
print("written picture on screen", bytes(memoryview(screen)[(4 * 128 + 4) * 4:(4 * 128 + 4) * 4 + 4]))


@micropython.viper
def tint(buf: ptr8, n: int):
    i = 0
    while i < n:
        buf[i] = (buf[i] * 3) >> 2
        i += 4


big = image(128, 128)
big.pen = color.rgb(100, 150, 200)
big.clear()
timed("viper over 128x128", lambda: tint(memoryview(big), 65536))

# a sheet like the sprite sheets, and the cost of blitting a 32x32 cell out of it
sheet = image(256, 256)
sheet.pen = color.rgb(255, 120, 60, 200)
sheet.clear()
src = rect(32, 64, 32, 32)
timed("blit 32x32 cell", lambda: screen.blit(sheet, src, rect(40, 40, 32, 32)), 200)
src2 = rect(32, 64, 12, 8)
timed("blit 12x8 cell", lambda: screen.blit(sheet, src2, rect(40, 40, 12, 8)), 200)
timed("blit 12x8 cell, ints", lambda: screen.blit(sheet, rect(32, 64, 12, 8), rect(41, 40, 12, 8)), 200)


def faded_cell():
    screen.alpha = 128
    screen.blit(sheet, src, rect(40, 40, 32, 32))
    screen.alpha = 255


timed("blit 32x32 at half alpha", faded_cell, 200)
timed("blit 128x48 alpha picture", lambda: screen.blit(sheet, rect(0, 0, 128, 48), rect(0, 80, 128, 48)), 50)
timed("copy whole screen", lambda: memoryview(screen).__setitem__(slice(None), memoryview(big)), 20)
screen.pen = color.rgb(255, 255, 255, 60)
timed("rectangle 1x1", lambda: screen.rectangle(10, 10, 1, 1), 200)
pts = [vec2(10, 0), vec2(20, 0), vec2(40, 128), vec2(20, 128)]
timed("ray polygon", lambda: screen.shape(shape.custom(pts)), 50)
screen.antialias = image.X4
timed("ray polygon X4", lambda: screen.shape(shape.custom(pts)), 50)
screen.antialias = image.OFF

# the fonts: how wide a reef's name is in each, drawn one under another
screen.pen = color.rgb(0, 30, 60)
screen.clear()
y = 0
for name in ("sins", "smart", "nope", "salty", "winds", "futile", "ignore", "teatime", "yesterday", "memo", "match", "torch", "awesome", "vest"):
    try:
        f = getattr(rom_font, name)
    except AttributeError:
        print("no font", name)
        continue
    screen.font = f
    w, h = screen.measure_text("Great Barrier Reef", 1)
    print("font", name, w, h)
    if y < 128:
        screen.pen = color.rgb(255, 255, 255)
        screen.text("Great Barrier Reef", vec2(1, y), 1)
        y += int(h) + 1
with open("/remote/cap/out/fonts.raw", "wb") as f:
    f.write(bytes(memoryview(screen)))
print("dir rom_font", [n for n in dir(rom_font) if not n.startswith("_")])
print("dir image", [n for n in dir(screen) if not n.startswith("_")])
