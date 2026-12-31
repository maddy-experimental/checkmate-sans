"""The same table after dark: the window turned down, and a lamp over a card that leans on Black's men.

python scene/card.py DIR
blender -b scene.blend -P scene/evening.py -- ASSETS DIR OUT.png [PERCENT] [SAMPLES]
The page shows it over the font's own picture until the first click, so everything has to be exactly where it is there.
"""
import bpy, math, os, random, runpy, sys
from mathutils import Matrix, Vector

a = sys.argv[sys.argv.index("--") + 1:]
ASSETS, CARD, OUT = (os.path.abspath(p) for p in a[:3])
S = bpy.context.scene
SQ, TOP = 0.05789, 0.0174
GW, GH = .400, .270

sys.argv = ["sides.py", "--", ASSETS, OUT, "0", a[4] if len(a) > 4 else "160"]
runpy.run_path(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sides.py"))

# every man on the spot, and turned the way, he has in the font (sprites.py)
masters = {o.name[7:]: o for o in bpy.data.objects if o.name.startswith("master_")}
men = []
for f in range(8):
    for r in (0, 1, 6, 7):
        stands = ("w" if r < 2 else "b") + ("P" if r in (1, 6) else "RNBQKBNR"[f])
        rnd = random.Random("abcdefgh"[f] + str(r + 1))
        for key in ("wK", "bK", "wQ", "bQ", "wR", "bR", "wB", "bB", "wN", "bN", "wP", "bP"):
            if key[1] == "P" and r in (0, 7):
                continue
            turn = rnd.uniform(-.2, .2) if key[1] in "N" else rnd.uniform(0, 6)
            x, y = (f - 3.5) * SQ + rnd.uniform(-.0012, .0012), (r - 3.5) * SQ + rnd.uniform(-.0012, .0012)
            if key == stands:
                o = masters[key].copy(); S.collection.objects.link(o)
                o.matrix_world = Matrix.Translation((x, y, TOP)) @ Matrix.Rotation(masters[key].rotation_euler.z + turn, 4, "Z")
                men.append(o)
bpy.context.view_layer.update()


def card():
    NX, NY = 96, 64
    v = []
    for j in range(NY + 1):
        for i in range(NX + 1):
            u, w = i / NX, j / NY
            z = .0035 * (2 * u - 1) ** 2 + .0045 * max(0, u - .7) ** 2 / .09 * (1 - w) + .0025 * max(0, .25 - u) / .25 * w ** 2 + .0004 * math.sin(7 * u + 4 * w)
            v.append(((u - .5) * GW, w * GH, z))
    f = [(k, k + 1, k + NX + 2, k + NX + 1) for j in range(NY) for i in range(NX) for k in (j * (NX + 1) + i,)]
    me = bpy.data.meshes.new("card"); me.from_pydata(v, [], f)
    uv = me.uv_layers.new(name="uv")
    for q in me.loops:
        j, i = divmod(q.vertex_index, NX + 1); uv.data[q.index].uv = (i / NX, j / NY)
    me.polygons.foreach_set("use_smooth", [True] * len(f))
    o = bpy.data.objects.new("card", me); S.collection.objects.link(o)
    s = o.modifiers.new("thick", "SOLIDIFY"); s.thickness, s.offset = .0013, -1
    b = o.modifiers.new("soft", "BEVEL"); b.width, b.segments, b.limit_method, b.angle_limit = .0004, 3, "ANGLE", math.radians(50)
    m = bpy.data.materials.new("card"); m.use_nodes = True; me.materials.append(m)
    n, l = m.node_tree.nodes, m.node_tree.links; p = n["Principled BSDF"]
    c, d, bump = n.new("ShaderNodeTexImage"), n.new("ShaderNodeTexImage"), n.new("ShaderNodeBump")
    c.image, d.image = bpy.data.images.load(f"{CARD}/card.png"), bpy.data.images.load(f"{CARD}/card_deep.png"); d.image.colorspace_settings.name = "Non-Color"
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .55, .0005
    l.new(c.outputs[0], p.inputs["Base Color"]); l.new(d.outputs[0], bump.inputs["Height"]); l.new(bump.outputs[0], p.inputs["Normal"])
    p.inputs["Roughness"].default_value = .78
    return o


o = card()
near, foot = -.052, TOP + .0016              # its lower edge stands on the board; how far back can it lean?
lean = 0
for q in men:
    for p in q.data.vertices:
        c = q.matrix_world @ p.co
        if abs(c.x) < GW / 2 and c.y > near + .02 and math.hypot(c.z - foot, c.y - near) < GH:
            lean = max(lean, math.atan2(c.z + .001 - foot, c.y - near))
o.location, o.rotation_euler = (.002, near, foot), (lean, 0, math.radians(-1.6))
bpy.context.view_layer.update()

window = next(q for q in S.objects if q.type == "LIGHT")
window.data.energy *= .08
next(q for q in S.world.node_tree.nodes if q.type == "BACKGROUND").inputs["Strength"].default_value *= .3
lamp = bpy.data.objects.new("lamp", bpy.data.lights.new("lamp", "SPOT")); S.collection.objects.link(lamp)
lamp.data.color, lamp.data.shadow_soft_size, lamp.data.energy = (1, .80, .56), .045, 50
lamp.data.spot_size, lamp.data.spot_blend = math.radians(42), 1
at = o.matrix_world @ Vector((0, GH * .47, 0))
lamp.location = at + Vector((-.38, .04, .88))
lamp.rotation_euler = (at - lamp.location).to_track_quat("-Z", "Y").to_euler()

S.render.resolution_percentage = int(a[3]) if len(a) > 3 else 100
S.cycles.use_adaptive_sampling, S.cycles.use_denoising = True, True
S.render.image_settings.file_format, S.render.image_settings.color_mode = "PNG", "RGB"
S.render.filepath = OUT
bpy.ops.render.render(write_still=True)
