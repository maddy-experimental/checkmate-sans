"""Photographs everything the font will need, one small crop at a time.

blender -b scene.blend --python scene/sprites.py -- OUTDIR

For each piece on each square, four pictures of the same crop:
  c_  the empty board                b_  the board with only the piece's shadow and reflection
  a_  the piece standing there       m_  the piece's outline as coverage (white on black)
src/pictures.py turns those into see-through glyphs. Finished files are skipped, so it can be stopped and restarted.
"""
import bpy, json, math, os, random, sys
from bpy_extras.object_utils import world_to_camera_view as project
from mathutils import Matrix, Vector

OUT = sys.argv[sys.argv.index("--") + 1]
os.makedirs(OUT, exist_ok=True)
S, SQ, TOP = bpy.context.scene, 0.05789, 0.0174
W, H = 1080, 1920
S.render.use_persistent_data = True
S.cycles.use_adaptive_sampling, S.cycles.adaptive_threshold = True, .02
S.render.image_settings.file_format, S.render.image_settings.color_depth = "PNG", "16"
S.render.image_settings.color_mode = "RGB"
masters = {o.name[7:]: o for o in bpy.data.objects if o.name.startswith("master_")}

# a second, empty scene for outlines: same camera, no lights, white pieces
M = bpy.data.scenes.new("mask")
M.camera = S.camera
M.render.engine, M.cycles.samples, M.cycles.use_denoising = "CYCLES", 64, False
M.view_settings.view_transform = "Raw"
M.render.resolution_x, M.render.resolution_y = W, H
M.render.image_settings.file_format, M.render.image_settings.color_mode = "PNG", "BW"
M.world = bpy.data.worlds.new("black"); M.world.color = (0, 0, 0)
white = bpy.data.materials.new("white")
nt = white.node_tree; nt.nodes.clear()
em, mo = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
nt.links.new(em.outputs[0], mo.inputs[0])


def shoot(scene, name, box, samples=None):
    path = f"{OUT}/{name}.png"
    if os.path.exists(path):
        return
    r = scene.render
    x0, y0, x1, y1 = box
    r.use_border = r.use_crop_to_border = True
    r.border_min_x, r.border_max_x = (x0 + .001) / W, (x1 + .001) / W
    r.border_min_y, r.border_max_y = 1 - (y1 - .001) / H, 1 - (y0 - .001) / H
    if samples:
        scene.cycles.samples = samples
    r.filepath = path[:-4] + ".part.png"
    bpy.ops.render.render(write_still=True, scene=scene.name)
    os.rename(r.filepath, path)


def bounds(o, left, right, up, down):
    pts = [project(S, S.camera, o.matrix_world @ Vector(c)) for c in o.bound_box]
    xs, ys = [p.x * W for p in pts], [(1 - p.y) * H for p in pts]
    return [max(0, int(min(xs) - left)), max(0, int(min(ys) - up)), min(W, int(max(xs) + right)), min(H, int(max(ys) + down))]


boxes = {}
if os.path.exists(f"{OUT}/boxes.json"):
    boxes = json.load(open(f"{OUT}/boxes.json"))


def photograph(name, ground, key, matrix, tall):
    """ground: a name for the empty crop, shared by every piece that stands there."""
    if os.path.exists(f"{OUT}/m_{name}.png"):
        return
    o = masters[key].copy(); S.collection.objects.link(o)
    o.matrix_world = matrix
    twin = bpy.data.objects.new("twin", masters[key].data.copy()); M.collection.objects.link(twin)
    twin.data.materials.clear(); twin.data.materials.append(white); twin.matrix_world = matrix
    bpy.context.view_layer.update()
    if ground not in boxes:
        boxes[ground] = bounds(tall or o, 26, 150, 10, 46)
    wide, tight = boxes[ground], bounds(o, 9, 9, 9, 9)
    o.hide_render = True
    shoot(S, f"c_{ground}", wide, 96)
    o.hide_render = False
    o.visible_camera = False
    shoot(S, f"b_{name}", wide, 96)
    o.visible_camera = True
    shoot(S, f"a_{name}", tight, 128)
    shoot(M, f"m_{name}", tight)
    boxes[name] = tight
    json.dump(boxes, open(f"{OUT}/boxes.json", "w"))
    data = twin.data
    bpy.data.objects.remove(o); bpy.data.objects.remove(twin); bpy.data.meshes.remove(data)


def standing(key, x, y, z, extra=0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(masters[key].rotation_euler.z + extra, 4, "Z")


# where everything on the paper is, for the handwriting
sheet = bpy.data.objects["sheet"]
grid = [project(S, S.camera, sheet.matrix_world @ v.co) for v in sheet.data.vertices]
json.dump({"nx": 72, "ny": 54, "grid": [(p.x * W, (1 - p.y) * H) for p in grid]}, open(f"{OUT}/sheet.json", "w"))
spots = {}
for f in range(8):
    for r in range(8):
        p = project(S, S.camera, Vector(((f - 3.5) * SQ, (r - 3.5) * SQ, TOP)))
        spots["abcdefgh"[f] + str(r + 1)] = (p.x * W, (1 - p.y) * H)
json.dump(spots, open(f"{OUT}/squares.json", "w"))

# the empty table, wide enough for a desktop screen
if not os.path.exists(f"{OUT}/base.png"):
    S.render.resolution_x, S.cycles.samples, S.cycles.adaptive_threshold = 3416, 320, .012
    S.render.filepath = f"{OUT}/base.part.png"
    bpy.ops.render.render(write_still=True); os.rename(S.render.filepath, f"{OUT}/base.png")
S.render.resolution_x, S.cycles.adaptive_threshold = W, .02

colours = "wb"
for r in range(8):
    for f in range(8):
        sq = "abcdefgh"[f] + str(r + 1)
        x, y = (f - 3.5) * SQ, (r - 3.5) * SQ
        rnd = random.Random(sq)
        for key in ("wK", "bK", "wQ", "bQ", "wR", "bR", "wB", "bB", "wN", "bN", "wP", "bP"):
            if key[1] == "P" and r in (0, 7):
                continue
            turn = rnd.uniform(-.2, .2) if key[1] in "N" else rnd.uniform(0, 6)
            photograph(f"{key}_{sq}", sq, key, standing(key, x + rnd.uniform(-.0012, .0012), y + rnd.uniform(-.0012, .0012), TOP, turn), None)
for n in range(15):
    for row, side, y in (("near", "b", -.304), ("far", "w", .300)):
        rnd = random.Random(row + str(n))
        jx, jy = rnd.uniform(-.004, .004), rnd.uniform(-.006, .006)
        for kind in "QRBNP":
            key = side + kind
            photograph(f"{key}_{row}{n}", f"{row}{n}", key, standing(key, -.242 + n * .0345 + jx, y + jy, 0, rnd.uniform(-.7, .7)), None)
BASE, HEAD, TALL = .0208, .0125, .088
for f in range(8):
    for r in range(8):
        sq = "abcdefgh"[f] + str(r + 1)
        for way, phi in (("right", -14), ("left", 194), ("near", -76)):
            tau = math.asin((BASE - HEAD) / TALL)
            axis = Vector((math.cos(math.radians(phi)) * math.cos(tau), math.sin(math.radians(phi)) * math.cos(tau), -math.sin(tau)))
            q = Vector((0, 0, 1)).rotation_difference(axis).to_matrix().to_4x4()
            at = Vector(((f - 3.5) * SQ, (r - 3.5) * SQ, TOP + BASE * math.cos(tau) + .0003)) - Vector((axis.x, axis.y, 0)) * .030
            for c in colours:
                photograph(f"{c}Kfallen_{sq}_{way}", f"{sq}_{way}", c + "K", Matrix.Translation(at) @ q @ Matrix.Rotation(2.1, 4, "Z"), None)
open(f"{OUT}/done", "w").write("ok")
