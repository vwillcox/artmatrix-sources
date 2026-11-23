# Times each part of a frame and of building a scene, on the board. Nothing is
# written to the board's storage.
import sys
import time
import json

sys.path.append("/")
import plugin_config as pc
_real = pc.plugin_config


def forced(name, defaults):
    if name == "coral_reefs":
        return dict(defaults, show="demo")
    return _real(name, defaults)


pc.plugin_config = forced
m = __import__("/remote/coral_reefs")
sm = m.scene_module
reefs = m.reefs
art = sm.art


def timed(label, job, times=1):
    a = time.ticks_us()
    for _ in range(times):
        job()
    print("%-28s %8.2f ms" % (label, time.ticks_diff(time.ticks_us(), a) / times / 1000))


# building
for rid, pale, dead in (("gbr_northern", 0.0, 0.0), ("florida_keys", 1.0, 0.25)):
    print("build", rid)
    timed("  whole Scene()", lambda: sm.Scene(rid, pale, dead))
    sc = sm.Scene(rid, pale, dead)
    look = reefs.LOOKS[reefs.BY_ID[rid][4]]
    top, deep, sand = look["water"]
    timed("  build_backdrop", lambda: sc.build_backdrop(look, sm.Rand(1), top, deep, sand))
    sc.sways = []
    timed("  build_reef", lambda: sc.build_reef(look, sm.Rand(1)))
    timed("  build_life", lambda: sc.build_life(look, sm.Rand(1)))
    timed("  make_card", lambda: m.make_card(rid, (0.0, 0, 28.0), None))
    pic = art.right["staghorn_brown"][0]
    timed("  recolour staghorn", lambda: art.recoloured(pic, 0.5, 0.5, 0.1, (10, 20, 30)), 10)

sc = sm.Scene("gbr_northern", 0.0, 0.0)
sc.draw(1000, 0.03)
ms = 2000
print("frame parts")
timed("whole draw", lambda: sc.draw(ms, 0.03), 30)
timed("backdrop copy", lambda: memoryview(screen).__class__, 1)


def copy():
    memoryview(screen)[:] = memoryview(sc.backdrop)


timed("backdrop copy", copy, 20)


def caustics():
    screen.alpha = 200
    screen.blit(sc.caustics[3], 0, sm.CAUSTIC_Y)
    screen.alpha = 100
    screen.blit(sc.caustics[4], 0, sm.CAUSTIC_Y)
    screen.alpha = 255


timed("caustics", caustics, 20)


def far():
    sc.far.update(0.03)
    sc.far.draw()


timed("far school (%d)" % len(sc.far.members), far, 20)
timed("mid layer blit", lambda: screen.blit(sc.mid, 0, sm.MID_TOP), 20)


def sways(layer):
    def job():
        for frames, x, y, lay, offset in sc.sways:
            if lay == layer:
                screen.blit(frames[(offset + 3) & 7], x, y)
    return job


print("sways", len([s for s in sc.sways if s[3] == 0]), len([s for s in sc.sways if s[3] == 1]))
timed("back sways", sways(0), 20)


def fish():
    for f in sc.fish:
        f.update(0.03)
        f.draw()


timed("fish (%d)" % len(sc.fish), fish, 20)


def fish_draw():
    for f in sc.fish:
        f.draw()


timed("fish draw only", fish_draw, 20)


def schools():
    for s in sc.schools:
        s.update(0.03)
        s.draw()


timed("schools (%d)" % sum(len(s.members) for s in sc.schools), schools, 20)
timed("front layer blit", lambda: screen.blit(sc.front, 0, sm.FRONT_TOP), 20)
timed("front sways", sways(1), 20)
timed("draw_light", lambda: sc.draw_light(ms, 0.03), 20)


def surface():
    screen.alpha = 255
    screen.blit(sc.surface[3], 0, 0)
    screen.alpha = 120
    screen.blit(sc.surface[4], 0, 0)
    screen.alpha = 255


timed("surface", surface, 20)


def rays():
    for i, ray in enumerate(sc.rays):
        x0, width, ph, slant = ray
        screen.pen = sc.ray_brushes[5]
        screen.shape(shape.custom([vec2(x0, 0), vec2(x0 + width, 0), vec2(x0 + width + 40 + width * 2.4, 112), vec2(x0 + 40, 112)]))


timed("rays (4)", rays, 20)


def rays_flat():
    pen = color.rgb(235, 255, 255, 30)
    for i, ray in enumerate(sc.rays):
        x0, width, ph, slant = ray
        screen.pen = pen
        screen.shape(shape.custom([vec2(x0, 0), vec2(x0 + width, 0), vec2(x0 + width + 40 + width * 2.4, 112), vec2(x0 + 40, 112)]))


timed("rays flat pen (4)", rays_flat, 20)


def snow():
    for s in sc.snow:
        screen.pen = sc.snow_pens[s[4]]
        screen.rectangle(int(s[0]), int(s[1]), 1, 1)


timed("snow draw (%d)" % len(sc.snow), snow, 20)
top, bottom, chip = m.make_card("gbr_northern", (0.0, 0, 28.0), None)


def card():
    screen.blit(top, 0, 0)
    screen.blit(bottom, 0, 98)


timed("card", card, 20)
prev = image(128, 128)


def fade():
    screen.alpha = 128
    screen.blit(prev, 0, 0)
    screen.alpha = 255


timed("fade", fade, 20)
