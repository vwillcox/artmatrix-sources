"""Bakes the whole galaxy into starlane/starmap.py as bytes (x, y, star class, danger
step per system, 128 px across) so the board can draw the galaxy map without
generating 1082 systems."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "starlane"))
import galaxy  # noqa: E402

systems = galaxy.around(0.0, 0.0, galaxy.RADIUS * 1.5)
out = bytearray()
for s in systems:
    x = int((s.x + galaxy.RADIUS) / (2 * galaxy.RADIUS) * 127.99)
    y = int((galaxy.RADIUS - s.y) / (2 * galaxy.RADIUS) * 127.99)
    out += bytes((max(0, min(127, x)), max(0, min(127, y)), s.star, min(3, int(s.danger * 4))))
text = "# made by tools/bakemap.py: every system as x, y (0-127), star class, danger 0-3\nMAP = %r\n" % bytes(out)
(ROOT / "starlane" / "starmap.py").write_text(text)
print(len(systems), "systems,", len(text), "bytes")
