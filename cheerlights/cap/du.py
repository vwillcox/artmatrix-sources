# Reads only: how much of the board's storage each folder uses, and the sizes of
# CheerLights Scenes' small files that a full disk can cut short.
#     uvx mpremote connect /dev/ttyACM0 run cap/du.py
import os


def size(path):
    total = 0
    try:
        for name, kind, _i, *rest in os.ilistdir(path):
            p = path.rstrip("/") + "/" + name
            if kind == 0x4000:
                total += size(p)
            else:
                total += rest[0] if rest else os.stat(p)[6]
    except OSError:
        pass
    return total


for top in sorted(os.listdir("/")):
    p = "/" + top
    if p == "/rom":
        continue
    try:
        is_dir = os.stat(p)[0] & 0x4000
    except OSError:
        continue
    print("%9d  %s" % (size(p) if is_dir else os.stat(p)[6], p))
print("--- /lib/plugins")
for name in sorted(os.listdir("/lib/plugins")):
    print("%9d  %s" % (size("/lib/plugins/" + name), name))
print("--- cheerlights small files")
for name in ("__init__.py", "config.html", "package.json"):
    try:
        print("%9d  %s" % (os.stat("/lib/plugins/cheerlights/" + name)[6], name))
    except OSError as e:
        print("missing", name, e)
