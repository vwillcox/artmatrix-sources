"""Renders one of the Advent Calendar's films (or the calendar's picture) in Blender 5.

    blender -b -P tools/render.py -- <name> <folder> [--frames 0,12,24] [--size 384]

<name> is a module in tools/films/: day01 ... day25 (one film each), or calendar (the
calendar's picture). Each defines build(), which makes its set from kit.py and returns how
many frames the loop has and pose(t), which moves everything for t from 0 to 1. Nothing uses
Blender's own animation. Frames are saved as PNGs in <folder>, for pack.py to shrink and pack.
"""
import importlib
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "films"))


def render(name, folder, frames=None, size=384):
    for obj in list(bpy.data.objects):
        bpy.data.objects.remove(obj, do_unlink=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.eevee.taa_render_samples = 24
    scene.view_settings.view_transform = "Standard"
    try:
        scene.eevee.use_raytracing = False
        scene.eevee.use_fast_gi = True
    except AttributeError:
        pass

    film = importlib.import_module(name)
    count, pose = film.build()
    os.makedirs(folder, exist_ok=True)
    for frame in (frames if frames is not None else range(count)):
        pose(frame / count)
        bpy.context.view_layer.update()
        scene.render.filepath = os.path.join(folder, f"{frame:03d}.png")
        bpy.ops.render.render(write_still=True)
    print(f"{name}: {count} frames")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    frames = [int(f) for f in args[args.index("--frames") + 1].split(",")] if "--frames" in args else None
    size = int(args[args.index("--size") + 1]) if "--size" in args else 384
    render(args[0], args[1], frames, size)
