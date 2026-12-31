"""Lays the printed card on the table, right of the board, and photographs it with the scene's own camera and window.

blender -b scene.blend -P scene/card_photo.py -- CARD.jpg OUTDIR [SAMPLES]
Leaves with.png, without.png, cover.png (the card's outline) and place.json (where it is, in picture pixels).
"""
import bpy, json, math, os, sys
from bpy_extras.object_utils import world_to_camera_view as project
from mathutils import Vector

a = sys.argv[sys.argv.index("--") + 1:]
CARD, OUT = os.path.abspath(a[0]), os.path.abspath(a[1])
os.makedirs(OUT, exist_ok=True)
S, W, H = bpy.context.scene, 3416, 1920             # the wide picture. The font's own 1080 are its middle
info = json.load(open(os.path.splitext(CARD)[0] + ".json"))
PW, PH = info["size"]
CW, CH = .36, .36 * PH / PW
NX, NY = 60, 56

verts, faces = [], []
for j in range(NY + 1):
    for i in range(NX + 1):
        u, v = i / NX, j / NY
        lift = .012 * max(0, u - .70) ** 2 / .09 * (.25 + .75 * v) + .004 * max(0, .25 - v) / .25 * max(0, .4 - u) / .4
        lift += .0006 * math.sin(u * 4 + v * 5) + .0006
        verts.append(((u - .5) * CW, (v - .5) * CH, lift + .0008))
for j in range(NY):
    for i in range(NX):
        k = j * (NX + 1) + i
        faces.append((k, k + 1, k + NX + 2, k + NX + 1))
me = bpy.data.meshes.new("card"); me.from_pydata(verts, [], faces)
uv = me.uv_layers.new(name="uv")
for loop in me.loops:
    j, i = divmod(loop.vertex_index, NX + 1)
    uv.data[loop.index].uv = (i / NX, j / NY)
me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
card = bpy.data.objects.new("card", me); S.collection.objects.link(card)
card.location, card.rotation_euler = (.482, .000, .0004), (0, 0, math.radians(-3.5))
paper = bpy.data.objects["sheet"].data.materials[0].copy()          # the score sheet's paper, with other words on it
next(n for n in paper.node_tree.nodes if n.type == "TEX_IMAGE").image = bpy.data.images.load(CARD)
me.materials.append(paper)
bpy.context.view_layer.update()

S.render.resolution_x, S.render.resolution_y, S.render.resolution_percentage = W, H, 100
at = lambda p: (lambda q: (q.x * W, (1 - q.y) * H))(project(S, S.camera, card.matrix_world @ Vector(p)))
pts = [at(v) for v in verts]
x0, x1 = int(min(p[0] for p in pts)) - 30, int(max(p[0] for p in pts)) + 100
y0, y1 = int(min(p[1] for p in pts)) - 30, int(max(p[1] for p in pts)) + 70


def on_paper(x, y):
    return at(verts[round((1 - y / PH) * NY) * (NX + 1) + round(x / PW * NX)])


l, t, r, b = info["link"]
json.dump({"box": [x0, y0, x1, y1], "link": [on_paper(*p) for p in ((l, t), (r, t), (r, b), (l, b))]}, open(f"{OUT}/place.json", "w"))
R = S.render
R.use_border = R.use_crop_to_border = True
R.border_min_x, R.border_max_x, R.border_min_y, R.border_max_y = (x0 + .001) / W, (x1 + .001) / W, 1 - (y1 - .001) / H, 1 - (y0 - .001) / H
R.image_settings.file_format, R.image_settings.color_mode = "PNG", "RGB"
S.cycles.samples, S.cycles.use_adaptive_sampling, S.cycles.adaptive_threshold = int(a[2]) if len(a) > 2 else 320, True, .012


def shoot(name):
    R.filepath = f"{OUT}/{name}.png"
    bpy.ops.render.render(write_still=True)


shoot("with")
card.hide_render = True
shoot("without")
# its outline: the card glowing white, everything else unlit and black
card.hide_render = False
for o in bpy.data.objects:
    if o is not card and o.type in ("MESH", "LIGHT"):
        o.hide_render = True
S.world = bpy.data.worlds.new("black"); S.world.color = (0, 0, 0)
glow = bpy.data.materials.new("glow"); glow.use_nodes = True
nt = glow.node_tree; nt.nodes.clear()
em, mo = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(em.outputs[0], mo.inputs[0])
me.materials[0] = glow
S.view_settings.view_transform, S.view_settings.look, S.cycles.samples, S.cycles.use_denoising = "Raw", "None", 128, False
shoot("cover")
print("PLACE", open(f"{OUT}/place.json").read())
