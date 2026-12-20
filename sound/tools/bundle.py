#!/usr/bin/env python3
"""Make one script that carries its own modules, for `mpremote run` (nothing is
mounted or written on the board):  tools/bundle.py OUT MAIN MODULE.py...
Each module's source is run into a namespace, which becomes a class standing in
for the module (MicroPython can't make module objects); MAIN's `import X` lines for
those modules are dropped."""
import os
import sys

out, main, mods = sys.argv[1], sys.argv[2], sys.argv[3:]
names = [os.path.splitext(os.path.basename(m))[0] for m in mods]
with open(out, "w") as f:
    for name, m in zip(names, mods):
        f.write(f"_g = {{'__name__': {name!r}}}\n")
        f.write(f"exec({open(m).read()!r}, _g)\n")
        f.write(f"class {name}:\n    pass\n")
        f.write(f"for _k, _v in _g.items():\n    setattr({name}, _k, _v)\n")
    for line in open(main):
        if line.strip() in [f"import {n}" for n in names]:
            continue
        f.write(line)
