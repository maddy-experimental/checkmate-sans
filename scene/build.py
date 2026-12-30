"""Builds the photograph in Blender: table, board, window light, clock, score sheet.

blender -b --python scene/build.py -- ASSETS OUT.blend
ASSETS holds the Poly Haven downloads (see README). Sizes are in metres.
"""
import bpy, math, random, sys
from mathutils import Vector, Matrix

ASSETS, OUT = sys.argv[sys.argv.index("--") + 1:][:2]
SQ = 0.05789                       # one square of the scanned board
TOP = 0.0174                       # height of the playing surface
SHEET_W, SHEET_H = 0.40, 0.30
SHEET_AT, SHEET_TURN = Vector((-0.022, -0.488, 0.0006)), math.radians(-1.8)

bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def square(file, rank):
    """Centre of a square. White sits at the camera, so rank 1 is nearest."""
    return Vector(((file - 3.5) * SQ, (rank - 3.5) * SQ, TOP))


def material(name, **k):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    for key, v in k.items():
        b.inputs[key.replace("_", " ")].default_value = v
    return m, m.node_tree.nodes, m.node_tree.links, b


def textured(name, folder, scale, tint=None, rough=None, turn=0, strength=.6, shift=0):
    m, n, l, b = material(name)
    co, mp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    mp.inputs["Rotation"].default_value = (0, 0, turn)
    mp.inputs["Location"].default_value = (shift, shift * .7, shift * .3)
    l.new(co.outputs["Object"], mp.inputs["Vector"])

    def image(kind, data):
        t = n.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(f"{ASSETS}/{folder}/{kind}")
        t.projection, t.projection_blend = "BOX", .2
        if data:
            t.image.colorspace_settings.name = "Non-Color"
        l.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t.outputs["Color"]
    colour = image("Diffuse.jpg", False)
    small = colour.node.image.copy(); small.scale(8, 8)          # the photo's own average, in linear light
    px = small.pixels[:]
    mean = [sum((v / 12.92 if v < .04045 else ((v + .055) / 1.055) ** 2.4) for v in px[c::4]) / (len(px) / 4) for c in range(3)]
    if tint:
        mix = n.new("ShaderNodeMix"); mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1
        l.new(colour, mix.inputs["A"]); mix.inputs["B"].default_value = (*[c / m for c, m in zip(tint, mean)], 1)
        colour = mix.outputs["Result"]
    l.new(colour, b.inputs["Base Color"])
    r = image("Rough.jpg", True)
    if rough:
        mr = n.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = rough
        l.new(r, mr.inputs["Value"]); r = mr.outputs["Result"]
    l.new(r, b.inputs["Roughness"])
    nm = n.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = strength
    l.new(image("nor_gl.jpg", True), nm.inputs["Color"]); l.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def add(kind, name, mat, at=(0, 0, 0), turn=(0, 0, 0), bevel=0, **k):
    getattr(bpy.ops.mesh, f"primitive_{kind}_add")(location=at, rotation=turn, **k)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width, b.segments = bevel, 4
    bpy.ops.object.shade_auto_smooth(angle=math.radians(40))
    return o


def box(name, size, mat, at, bevel=0, turn=(0, 0, 0)):
    o = add("cube", name, mat, at, turn, 0, size=1)
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("b", "BEVEL"); b.width, b.segments = bevel, 4
    return o


# ---- the scanned chess set -------------------------------------------------
bpy.ops.import_scene.gltf(filepath=f"{ASSETS}/chess_set/chess_set.gltf")
masters = {}
for o in list(bpy.data.objects):
    if not o.name.startswith("piece_"):
        continue
    _, kind, colour, *_ = o.name.split("_")
    key = ("w" if colour == "white" else "b") + {"knight": "N"}.get(kind, kind[0].upper())
    if key in masters:
        bpy.data.objects.remove(o)
    else:
        masters[key] = o
        o.name = f"master_{key}"
        o.parent = None
        o.rotation_mode = "XYZ"
        o.location, o.rotation_euler, o.scale = (0, 0, -50), (0, 0, math.pi), (1, 1, 1)
bpy.data.objects.remove(bpy.data.objects["board"])

# turned boxwood and ebonised wood, instead of the scan's marble
box_wood = textured("boxwood", "fine_grained_wood", 9, tint=(.62, .40, .19), rough=(.20, .36), strength=.15)
ebony = textured("ebony", "fine_grained_wood", 9, tint=(.017, .012, .010), rough=(.16, .30), strength=.15)
for key, o in masters.items():
    o.data.materials.clear()
    o.data.materials.append(box_wood if key[0] == "w" else ebony)
    if key[1] == "N":   # players turn their knights to show the horse
        o.rotation_euler.z += math.radians(62 if key[0] == "w" else -50)

# an inlaid board: 64 separate squares, each cut from a different bit of the plank
rnd = random.Random(4)
light = [textured(f"maple{i}", "fine_grained_wood", 4.3, tint=t, rough=(.20, .34), strength=.12, shift=i * .37)
         for i, t in enumerate(((.56, .38, .20), (.50, .33, .165), (.60, .41, .225)))]
brown = [textured(f"walnut{i}", "rosewood_veneer1", 3.1, tint=t, rough=(.18, .32), strength=.12, shift=i * .29)
         for i, t in enumerate(((.115, .052, .026), (.090, .042, .023), (.135, .062, .031)))]
border = textured("border", "rosewood_veneer1", 2.6, tint=(.075, .034, .018), rough=(.2, .34), strength=.15)
for f in range(8):
    for r in range(8):
        at = square(f, r)
        box(f"sq_{f}{r}", (SQ - .00012, SQ - .00012, .004), rnd.choice(brown if (f + r) % 2 == 0 else light), (at.x, at.y, TOP - .002))
half = 4 * SQ
box("inlay", (2 * half + .007, 2 * half + .007, .012), light[1], (0, 0, TOP - .0062))
box("frame", (2 * half + .056, 2 * half + .056, .0168), border, (0, 0, TOP - .0086), .003)

# ---- table and hall --------------------------------------------------------
table = textured("table", "wood_table_worn", 1.3, tint=(.060, .050, .040), rough=(.34, .62), turn=math.pi / 2)
box("table_top", (3.2, 1.62, .04), table, (0, .02, -.02), .006)
dark, *_ = material("hall", Base_Color=(.012, .011, .010, 1), Roughness=1)
add("plane", "back_wall", textured("wall", "dark_wood", .5, tint=(.02, .016, .013), rough=(.4, .8)), (0, 3.4, 0), (math.pi / 2, 0, 0), size=14)
add("plane", "floor", dark, (0, 0, -.76), size=16)

# ---- the window: real panes and bars, so the light has a shape --------------
sun = bpy.data.lights.new("window", "AREA")
sun.shape, sun.size, sun.size_y, sun.energy, sun.color = "RECTANGLE", .95, 1.35, 165, (1, .93, .83)
w = bpy.data.objects.new("window", sun)
scene.collection.objects.link(w)
w.location = (-1.72, .95, 1.02)
w.rotation_euler = (Vector((0, 0, .05)) - w.location).to_track_quat("-Z", "Y").to_euler()
frame = bpy.data.objects.new("bars", None); scene.collection.objects.link(frame)
frame.matrix_world = w.matrix_world.copy() if False else Matrix.LocRotScale(w.location, w.rotation_euler, None)
for size, at in [((.05, 1.4, .02), (0, 0, -.03))] + [((1.0, .05, .02), (0, y, -.03)) for y in (-.34, .22)]:
    b = box("bar", size, dark, (0, 0, 0)); b.parent = frame; b.location = at
world = bpy.data.worlds.new("w"); scene.world = world; world.use_nodes = True
n, l = world.node_tree.nodes, world.node_tree.links
env = n.new("ShaderNodeTexEnvironment"); env.image = bpy.data.images.load(f"{ASSETS}/reading_room.hdr")
co, mp = n.new("ShaderNodeTexCoord"), n.new("ShaderNodeMapping")
mp.inputs["Rotation"].default_value = (0, 0, math.radians(200))
l.new(co.outputs["Generated"], mp.inputs["Vector"]); l.new(mp.outputs["Vector"], env.inputs["Vector"])
l.new(env.outputs["Color"], n["Background"].inputs["Color"]); n["Background"].inputs["Strength"].default_value = .14

# ---- score sheet: a grid that curls a little at the corners -----------------
NX, NY = 72, 54
verts, faces = [], []
for j in range(NY + 1):
    for i in range(NX + 1):
        u, v = i / NX, j / NY
        lift = .010 * max(0, u - .72) ** 2 / .0784 * (.35 + .65 * (1 - v)) + .003 * max(0, .2 - u) / .2 * v
        lift += .0007 * math.sin(u * 5 + v * 3)
        verts.append(((u - .5) * SHEET_W, (v - .5) * SHEET_H, lift + .0008))
for j in range(NY):
    for i in range(NX):
        a = j * (NX + 1) + i
        faces.append((a, a + 1, a + NX + 2, a + NX + 1))
me = bpy.data.meshes.new("sheet"); me.from_pydata(verts, [], faces)
uv = me.uv_layers.new(name="uv")
for loop in me.loops:
    j, i = divmod(loop.vertex_index, NX + 1)
    uv.data[loop.index].uv = (i / NX, j / NY)
me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
sheet = bpy.data.objects.new("sheet", me); scene.collection.objects.link(sheet)
sheet.location, sheet.rotation_euler = SHEET_AT, (0, 0, SHEET_TURN)
m, n, l, b = material("paper", Roughness=.82)
t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{ASSETS}/sheet.jpg")
l.new(t.outputs["Color"], b.inputs["Base Color"])
me.materials.append(m)

# ---- the clock ---------------------------------------------------------------
brass, *_ = material("brass", Base_Color=(.62, .43, .19, 1), Metallic=1, Roughness=.28)
steel, *_ = material("steel", Base_Color=(.55, .55, .54, 1), Metallic=1, Roughness=.25)
black, *_ = material("hands", Base_Color=(.01, .01, .012, 1), Roughness=.35)
case = textured("case", "rosewood_veneer1", 3.2, tint=(.19, .072, .028), rough=(.16, .34))
glass, *_ = material("glass", Roughness=.02, IOR=1.45, Transmission_Weight=1)
CX, CY = -.035, .455
TILT = math.radians(-9)
clock = bpy.data.objects.new("clock", None); scene.collection.objects.link(clock)
clock.location, clock.rotation_euler = (CX, CY, 0), (TILT, 0, math.radians(-7))


def on_clock(o, at, turn=(0, 0, 0)):
    o.parent = clock; o.location = at; o.rotation_euler = turn
    return o


on_clock(box("case", (.285, .066, .128), case, (0, 0, 0), .007), (0, 0, .072))
on_clock(box("foot", (.305, .082, .014), case, (0, 0, 0), .004), (0, 0, .009))
for side, (hour, minute) in ((-1, (10, 8)), (1, (9, 41))):
    x, y, z = side * .069, -.0335, .076
    face_mat, n, l, b = material(f"dial{side}", Roughness=.55)
    t = n.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(f"{ASSETS}/dial.png"); l.new(t.outputs["Color"], b.inputs["Base Color"])
    d = add("circle", "dial", face_mat, vertices=96, radius=.0485, fill_type="NGON", calc_uvs=True)
    on_clock(d, (x, y - .0006, z), (math.pi / 2, 0, 0))
    on_clock(add("torus", "bezel", brass, major_radius=.0495, minor_radius=.0032, major_segments=96, minor_segments=16), (x, y - .001, z), (math.pi / 2, 0, 0))
    for length, width, angle in ((.026, .0042, (hour + minute / 60) * 30), (.040, .0026, minute * 6)):
        h = box("hand", (width, length, .0008), black, (0, 0, 0))
        h.data.transform(Matrix.Translation((0, length / 2 - .005, 0)))
        on_clock(h, (x, y - .0026, z), (math.pi / 2, 0, 0)); h.rotation_euler = (Matrix.Rotation(math.radians(angle), 3, "Y") @ Matrix.Rotation(math.pi / 2, 3, "X")).to_euler()
    on_clock(add("cylinder", "pin", brass, radius=.0032, depth=.004, vertices=32), (x, y - .003, z), (math.pi / 2, 0, 0))
    down = .006 if side < 0 else 0
    on_clock(add("cylinder", "stem", steel, radius=.0042, depth=.026, vertices=32), (x, 0, .146 - down))
    on_clock(add("cylinder", "button", steel, .0015 and (0, 0, 0), (0, 0, 0), .0015, radius=.0105, depth=.007, vertices=48), (x, 0, .160 - down))

# ---- pencil and tea ----------------------------------------------------------
lacquer, *_ = material("lacquer", Base_Color=(.30, .014, .012, 1), Roughness=.27)
cedar = textured("cedar", "fine_grained_wood", 9, tint=(.50, .29, .15), rough=(.5, .7))
lead, *_ = material("lead", Base_Color=(.36, .02, .02, 1), Roughness=.6)
pencil = bpy.data.objects.new("pencil", None); scene.collection.objects.link(pencil)
R = .0041
for name, mat, length, r1, r2, at, sides in (("body", lacquer, .138, R, R, 0, 6), ("cone", cedar, .0165, R * .97, .0012, .07725, 24), ("tip", lead, .0040, .0012, .0003, .0875, 24), ("end", cedar, .0004, R * .9, R * .9, -.0691, 6)):
    o = add("cone", name, mat, vertices=sides, radius1=r1, radius2=r2, depth=length)
    o.parent, o.location = pencil, (0, 0, at)
pencil.location, pencil.rotation_euler = (.222, -.50, R + .0004), (math.radians(90), 0, math.radians(-11))
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=f"{ASSETS}/tea_set_01/tea_set_01.gltf")
for o in set(bpy.data.objects) - before:
    if not any(k in o.name for k in ("cup_small_01", "saucer_circular_03")):
        o.hide_render = True
    else:
        o.parent, o.rotation_mode = None, "XYZ"
        o.location = (.235, .44, .006 if "cup" in o.name else 0)
        o.rotation_euler = (0, 0, math.radians(-40))
    print("TEA", o.name, tuple(round(v, 3) for v in o.matrix_world.translation), tuple(round(v, 3) for v in o.dimensions), o.hide_render)

# ---- camera ------------------------------------------------------------------
cam = bpy.data.cameras.new("cam"); c = bpy.data.objects.new("cam", cam)
scene.collection.objects.link(c); scene.camera = c
aim = Vector((0, -.078, 0))
elev, dist = math.radians(47), 1.92
c.location = aim + Vector((0, -math.cos(elev), math.sin(elev))) * dist
c.rotation_euler = (aim - c.location).to_track_quat("-Z", "Y").to_euler()
cam.sensor_fit, cam.sensor_height, cam.lens = "VERTICAL", 36, 66
cam.dof.use_dof, cam.dof.aperture_fstop = True, 5.6
cam.dof.focus_distance = (Vector((0, -.12, .03)) - c.location).length

r = scene.render
r.engine = "CYCLES"
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
scene.cycles.use_denoising, scene.cycles.denoiser = True, "OPENIMAGEDENOISE"
scene.cycles.samples = 64
scene.view_settings.view_transform, scene.view_settings.look = "AgX", "AgX - Medium High Contrast"
bpy.ops.file.make_paths_absolute()
bpy.ops.wm.save_as_mainfile(filepath=OUT)
