# Advent Calendar: a 5 x 7 pixel font for the doors' numbers and the "TEST" mark, from
# CheerLights Scenes' font. Seven rows of five dots a glyph, packed seven bytes a glyph.

GLYPHS = (
    ".###. #...# #..## #.#.# ##..# #...# .###.",  # 0
    "..#.. .##.. ..#.. ..#.. ..#.. ..#.. .###.",  # 1
    ".###. #...# ....# ...#. ..#.. .#... #####",  # 2
    "##### ...#. ..#.. ...#. ....# #...# .###.",  # 3
    "...#. ..##. .#.#. #..#. ##### ...#. ...#.",  # 4
    "##### #.... ####. ....# ....# #...# .###.",  # 5
    "..##. .#... #.... ####. #...# #...# .###.",  # 6
    "##### ....# ...#. ..#.. .#... .#... .#...",  # 7
    ".###. #...# #...# .###. #...# #...# .###.",  # 8
    ".###. #...# #...# .#### ....# ...#. .##..",  # 9
    "##### ..#.. ..#.. ..#.. ..#.. ..#.. ..#..",  # T
    "##### #.... #.... ####. #.... #.... #####",  # E
    ".#### #.... #.... .###. ....# ....# ####.",  # S
)
CHARS = "0123456789TES"
FONT = bytearray(7 * len(GLYPHS))
for _n, _g in enumerate(GLYPHS):
    for _r, _row in enumerate(_g.split()):
        _v = 0
        for _c in _row:
            _v = (_v << 1) | (1 if _c == "#" else 0)
        FONT[_n * 7 + _r] = _v
del GLYPHS


def width(text, s=1):
    return (len(text) * 6 - 1) * s


def draw(K, fb, text, x, y, s, word, shadow=None):
    for ch in text:
        n = CHARS.find(ch)
        if n >= 0:
            if shadow is not None:
                K.glyph(fb, FONT, n * 7, x + s, y + s, s, shadow)
            K.glyph(fb, FONT, n * 7, x, y, s, word)
        x += 6 * s
