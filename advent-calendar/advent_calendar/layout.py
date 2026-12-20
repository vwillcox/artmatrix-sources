# Advent Calendar: where the 25 doors are on the 128 x 128 card. tools/ reads this file too
# (the Blender scripts and pack.py), so it stays plain data that both Pythons understand.

# the doors' numbers, row by row, in the traditional muddle; 25 is in the middle
ORDER = (
    7, 18, 2, 23, 11,
    14, 4, 20, 9, 16,
    1, 12, 25, 21, 5,
    19, 8, 15, 3, 22,
    10, 24, 6, 17, 13,
)
LEFT = 6  # the first door's left and top edge
PITCH = 24  # door to door
SIZE = 20  # each door is this square
HOLE = 18  # the hole behind it (inside its 1 px edge), where the thumbnail goes
THUMB = HOLE  # thumbnails are this square: tools/pack.py makes them so
ZOOM = 24  # the square of the card the screen shows when zoomed in on a door


def door(n):
    # (x, y) of door n's top left corner
    i = ORDER.index(n)
    return LEFT + (i % 5) * PITCH, LEFT + (i // 5) * PITCH
