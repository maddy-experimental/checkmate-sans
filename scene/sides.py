"""What lies further along the table. Only seen on wide screens, so only the outer tiles come from this render.

blender -b scene.blend -P scene/sides.py -- ASSETS OUT.png [PERCENT] [SAMPLES]      0 PERCENT takes no picture
"""
import bpy, math, os, sys
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
ASSETS, OUT = os.path.abspath(a[0]), os.path.abspath(a[1])
S = bpy.context.scene


def bring(name, file):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=f"{ASSETS}/{name}/{file}")
    bpy.context.view_layer.update()
    return [o for o in set(bpy.data.objects) - before if o.type == "MESH"]


def lay(o, at, turn):
    """Put an object down by its middle, lowest point on `at`."""
    o.parent, o.rotation_mode = None, "XYZ"
    o.rotation_euler, o.location = turn, (0, 0, 0)
    bpy.context.view_layer.update()
    c = [o.matrix_world @ Vector(v) for v in o.bound_box]
    mid = [(min(v[i] for v in c) + max(v[i] for v in c)) / 2 for i in range(2)]
    o.location = (at[0] - mid[0], at[1] - mid[1], at[2] - min(v.z for v in c))
    return max(v.z for v in c) - min(v.z for v in c)


# opening books, lying flat, far enough right to throw no shadow on the board
books = sorted(bring("book_encyclopedia_set_01", "book_encyclopedia_set_01_2k.gltf"), key=lambda o: o.name)
z = 0
for o, turn, dx in zip(books[2:5], (8, -5, 14), (0, .008, -.006)):
    thin = min(range(3), key=lambda i: o.dimensions[i])
    flat = {0: (0, math.pi / 2, 0), 1: (math.pi / 2, 0, 0), 2: (0, 0, 0)}[thin]
    z += lay(o, (.66 + dx, .33, z), (flat[0], flat[1], flat[2] + math.radians(turn)))
for o in books:
    o.hide_render = o not in books[2:5]
for o in bring("round_spectacles", "round_spectacles.gltf"):
    lay(o, (.60, -.36, 0), (o.rotation_euler.x, o.rotation_euler.y, math.radians(24)))
    nt = next(m for m in o.data.materials if m.name.endswith("_glass")).node_tree     # comes in nearly black
    clear, shine, mix = (nt.nodes.new("ShaderNode" + k) for k in ("BsdfTransparent", "BsdfAnisotropic", "MixShader"))
    clear.inputs["Color"].default_value, shine.inputs["Roughness"].default_value = (.9, .92, .9, 1), .03
    mix.inputs["Fac"].default_value = .1
    nt.links.new(clear.outputs[0], mix.inputs[1]); nt.links.new(shine.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])

# the other player's score sheet, and the ones already filled in
page = bpy.data.objects["sheet"]
for x, y, turn, lift in ((-.66, -.30, 9, 0), (-.645, -.285, 2, .0012), (-.67, -.31, -5, .0024)):
    o = page.copy(); S.collection.objects.link(o)
    o.location = page.location + Vector((x - page.location.x, y - page.location.y, lift))
    o.rotation_euler = (page.rotation_euler.x, page.rotation_euler.y, math.radians(turn))

S.render.resolution_x, S.render.resolution_y = 3416, 1920
S.render.resolution_percentage = int(a[2]) if len(a) > 2 else 100
S.cycles.samples = int(a[3]) if len(a) > 3 else 320
S.cycles.adaptive_threshold = .012
S.render.filepath = OUT
if "0" not in a[2:3]:                 # evening.py only wants the things on the table
    bpy.ops.render.render(write_still=True)
