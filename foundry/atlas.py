# where things are in the sprite sheet (data/spr.bin, 256 x 192, 32 x 32 cells, 8 a row),
# shared by the board and tools/spritegen.py
SHEET_W = 256
SHEET_H = 192
CELL = 32
COLS = 8

DRONE = 0  # 8 angles
DRUM = 8  # 4 angles x 2 roll phases
WALKER = 16  # 2 strides x 8 angles
ARM = 32  # hatch, half out, out, welding
KIT = 36
CHARGE = 37
KEY = 38
BLOB = 39  # a hot blob, tinted per shooter
BOOM = 40  # 3 frames of a blast
WRECK_DRONE = 43
WRECK_DRUM = 44
WRECK_WALKER = 45
SPARK = 46
BEACON = 47  # the light over the exit

# the robot's tool, drawn flat at the bottom of the view (data/tool.bin)
TOOL_W = 44
TOOL_H = 32
