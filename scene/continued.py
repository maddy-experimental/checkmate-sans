"""Photographs the same table with a continuation page on it. Only the strip with the paper is used.

blender -b scene.blend -P scene/continued.py -- PAGE.jpg OUT.png
"""
import bpy, sys

page, out = sys.argv[sys.argv.index("--") + 1:]
S = bpy.context.scene
for n in bpy.data.objects["sheet"].data.materials[0].node_tree.nodes:
    if n.type == "TEX_IMAGE" and "sheet" in n.image.filepath:
        n.image = bpy.data.images.load(page)
S.render.resolution_x, S.render.resolution_y = 1080, 1920
S.cycles.samples, S.cycles.adaptive_threshold = 320, .012
S.render.use_border, S.render.use_crop_to_border = True, False
S.render.border_min_x, S.render.border_max_x, S.render.border_min_y, S.render.border_max_y = 0, 1, 0, .35
S.render.filepath = out
bpy.ops.render.render(write_still=True)
