"""Build Capy + Pip in Blender and animate them from a timeline.

Run inside Blender:
  blender -b --python scene.py -- build/test            render all frames
  blender -b --python scene.py -- build/test --still 90 render one frame to still.png
"""
import json, math, os, sys

import bpy
from mathutils import Euler, Matrix, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ["build/test"]
OUT = os.path.abspath(argv[0])
STILL = int(argv[argv.index("--still") + 1]) if "--still" in argv else None
ENGINE = argv[argv.index("--engine") + 1] if "--engine" in argv else "eevee"
SAMPLES = int(argv[argv.index("--samples") + 1]) if "--samples" in argv else 32
RANGE = (int(argv[argv.index("--range") + 1]), int(argv[argv.index("--range") + 2])) if "--range" in argv else None
TL = json.load(open(os.path.join(OUT, "timeline.json")))
FPS, NF = TL["fps"], TL["frames"]

# ---------------------------------------------------------------- helpers
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
_mats = {}


def mat(name, rgb, rough=0.55, emit=0.0, sss=0.0):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    if "Subsurface Weight" in b.inputs and sss:
        b.inputs["Subsurface Weight"].default_value = sss
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    _mats[name] = m
    return m


def hexc(h):
    """sRGB hex -> linear rgb, so colours match what we pick."""
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def ball(name, loc, scale, material, parent=None, seg=48, smooth=True):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=seg, ring_count=seg // 2, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.location = loc
    if smooth:
        bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def box(name, loc, scale, material, parent=None, bevel=0.3):
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, 0))
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.location = loc
    m = o.modifiers.new("bevel", "BEVEL")
    m.width, m.segments = bevel, 8
    m.limit_method = "NONE"
    bpy.ops.object.shade_smooth()
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    scene.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    if parent:
        o.parent = parent
    return o


def key(o, *paths, f):
    for p in paths:
        o.keyframe_insert(data_path=p, frame=f)


# ---------------------------------------------------------------- palette
BROWN, BROWN_D, BROWN_L = hexc("a8724a"), hexc("7a4e30"), hexc("c4946a")
YEL, ORANGE = hexc("ffd23f"), hexc("ff8c2a")
BLACK, WHITE = hexc("1d1a1c"), hexc("ffffff")
M = dict(
    brown=mat("brown", BROWN, 0.75, sss=0.05), brown_d=mat("brown_d", BROWN_D, 0.7),
    snout=mat("snout", BROWN_L, 0.7), black=mat("black", BLACK, 0.25), white=mat("white", WHITE, 0.3),
    yel=mat("yel", YEL, 0.6, sss=0.08), orange=mat("orange", ORANGE, 0.45),
    grass=mat("grass", hexc("8fd16a"), 0.9), grass_d=mat("grass_d", hexc("5fb24a"), 0.85),
    bush=mat("bush", hexc("4fa64a"), 0.8), trunk=mat("trunk", hexc("8a5a3c"), 0.85),
    pond=mat("pond", hexc("6cc6ec"), 0.15), phone=mat("phone", hexc("2b2d42"), 0.35),
    screen=mat("screen", hexc("ff3b3b"), 0.4, emit=2.5), cloud=mat("cloud", WHITE, 0.9),
    flower=mat("flower", hexc("ff7eb6"), 0.6), flower2=mat("flower2", hexc("fff07a"), 0.6),
)

# ---------------------------------------------------------------- world + set
world = bpy.data.worlds.new("sky")
scene.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (*hexc("aee3ff"), 1)
bg.inputs["Strength"].default_value = 0.9

bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, 0))
ground = bpy.context.active_object
ground.data.materials.append(M["grass"])
# rolling hills behind
for x, y, r, s in [(-9, 22, 9, 0.35), (6, 26, 12, 0.3), (18, 20, 8, 0.4), (-22, 24, 10, 0.3)]:
    ball("hill", (x, y, 0), (r, r * 0.8, r * s), M["grass_d"])
# pond at the back right
ball("pond", (4.2, 6.5, 0.0), (2.6, 1.4, 0.04), M["pond"])
# tree at the back left
bpy.ops.mesh.primitive_cylinder_add(radius=0.28, depth=3.0, location=(-3.4, 5.5, 1.5))
bpy.context.active_object.data.materials.append(M["trunk"])
for dx, dz, r in [(0, 3.4, 1.5), (-0.9, 2.9, 1.1), (0.9, 3.0, 1.15), (0, 4.4, 1.0)]:
    ball("leaves", (-3.4 + dx, 5.5, dz), (r, r, r), M["bush"])
for x, y, r in [(2.6, 3.2, 0.55), (3.3, 3.5, 0.4), (-2.3, 2.6, 0.45), (-1.7, 3.0, 0.32), (5.5, 4, 0.7)]:
    ball("bush", (x, y, r * 0.5), (r, r, r * 0.9), M["bush"])
for i, (x, y) in enumerate([(-2.0, 0.6), (2.0, -0.4), (-0.6, 2.0), (1.4, 1.8), (-2.8, 1.5), (2.7, 0.9)]):
    ball("flower", (x, y, 0.08), (0.09, 0.09, 0.07), M["flower" if i % 2 else "flower2"])
clouds = []
for x, z, s in [(-3.5, 9.5, 1.0), (3.0, 11, 1.3), (0.2, 13.2, 0.8)]:
    c = empty("cloud", (x, 18, z))
    for dx, dz, r in [(0, 0, 0.9), (-0.9, -0.2, 0.65), (0.9, -0.15, 0.7), (0.35, 0.4, 0.6)]:
        ball("puff", (dx * s, 0, dz * s), (r * s, r * s * 0.7, r * s * 0.85), M["cloud"], parent=c)
    clouds.append(c)

# ---------------------------------------------------------------- Capy
CAPY_POS = Vector((0.7, 0.25, 0))
capy = empty("Capy", CAPY_POS, (0, 0, math.radians(-40)))
cbody = empty("CapyBody", parent=capy)       # breathing scales this
ball("c_body", (0, 0.4, 0.7), (0.8, 1.15, 0.68), M["brown"], cbody)
chead = empty("CapyHead", (0, -0.72, 1.08), parent=cbody)
# capybara head: a long, flat-topped rounded block
box("c_head", (0, -0.12, 0.05), (0.42, 0.64, 0.42), M["brown"], chead, bevel=0.8)
box("c_muzzle", (0, -0.55, -0.06), (0.38, 0.3, 0.35), M["brown"], chead, bevel=0.85)
box("c_nose", (0, -0.78, 0.08), (0.22, 0.07, 0.12), M["brown_d"], chead, bevel=0.8)
for sx in (-1, 1):
    ball("c_nostril", (0.1 * sx, -0.89, 0.13), (0.035, 0.02, 0.018), M["brown_d"], chead)
    ball("c_ear", (0.3 * sx, 0.36, 0.43), (0.085, 0.06, 0.085), M["brown_d"], chead)
capy_eyes = []
for sx in (-1, 1):
    e = ball("c_eye", (0.41 * sx, -0.12, 0.26), (0.09, 0.09, 0.04), M["black"], chead)
    capy_eyes.append(e)
capy_mouth = ball("c_mouth", (0, -0.74, -0.2), (0.1, 0.05, 0.01), M["black"], chead)
for sx, sy in [(-1, -0.3), (1, -0.3), (-1, 1.0), (1, 1.0)]:
    ball("c_leg", (0.46 * sx, sy, 0.17), (0.17, 0.19, 0.22), M["brown_d"], capy)

# ---------------------------------------------------------------- Pip
PIP_POS = Vector((-0.95, -0.75, 0))
pip = empty("Pip", PIP_POS, (0, 0, math.radians(28)))
pbody = empty("PipBody", parent=pip)         # squash & stretch here
ball("p_body", (0, 0, 0.46), (0.42, 0.4, 0.4), M["yel"], pbody)
phead = empty("PipHead", (0, -0.04, 1.0), parent=pbody)
ball("p_head", (0, 0, 0), (0.35, 0.33, 0.34), M["yel"], phead)
ball("p_tuft", (0.02, 0.05, 0.34), (0.06, 0.06, 0.12), M["yel"], phead)
ball("p_tuft2", (-0.08, 0.06, 0.31), (0.05, 0.05, 0.09), M["yel"], phead)
pip_eyes = []
for sx in (-1, 1):
    e = empty("p_eye", (0.14 * sx, -0.25, 0.08), parent=phead)
    ball("p_white", (0, 0, 0), (0.12, 0.07, 0.13), M["white"], e)
    ball("p_pupil", (0, -0.055, -0.01), (0.07, 0.04, 0.085), M["black"], e)
    ball("p_shine", (0.025, -0.09, 0.04), (0.022, 0.012, 0.022), M["white"], e)
    pip_eyes.append(e)
ball("p_beak", (0, -0.36, -0.08), (0.16, 0.13, 0.055), M["orange"], phead)
pip_jaw = ball("p_jaw", (0, -0.33, -0.14), (0.13, 0.11, 0.045), M["orange"], phead)
pip_wings = []
for sx in (-1, 1):
    w = empty("p_wingpivot", (0.38 * sx, 0, 0.62), parent=pbody)
    ball("p_wing", (0.05 * sx, 0, -0.17), (0.11, 0.17, 0.24), M["yel"], w)
    pip_wings.append((w, sx))
for sx in (-1, 1):
    ball("p_foot", (0.15 * sx, -0.12, 0.03), (0.11, 0.16, 0.035), M["orange"], pip)
phone = empty("Phone")                       # placed in world space every frame
PHONE_LOCAL = Matrix.Translation((0.52, -0.2, 0.62)) @ Euler((math.radians(80), 0, math.radians(-25))).to_matrix().to_4x4()
box("phone", (0, 0, 0), (0.15, 0.025, 0.27), M["phone"], phone, bevel=0.05)
box("screen", (0, -0.027, 0.015), (0.115, 0.004, 0.21), M["screen"], phone, bevel=0.015)

# ---------------------------------------------------------------- camera + light
cam_data = bpy.data.cameras.new("cam")
cam_data.lens = 38
cam = bpy.data.objects.new("cam", cam_data)
scene.collection.objects.link(cam)
scene.camera = cam
target = empty("cam_target", (0, 0.2, 1.3))
c = cam.constraints.new("TRACK_TO")
c.target, c.track_axis, c.up_axis = target, "TRACK_NEGATIVE_Z", "UP_Y"

sun = bpy.data.lights.new("sun", "SUN")
sun.energy, sun.angle = 3.2, math.radians(12)
sun.color = (1.0, 0.96, 0.9)
so = bpy.data.objects.new("sun", sun)
scene.collection.objects.link(so)
so.rotation_euler = (math.radians(50), math.radians(10), math.radians(-35))
fill = bpy.data.lights.new("fill", "AREA")
fill.energy, fill.size = 400, 6
fo = bpy.data.objects.new("fill", fill)
scene.collection.objects.link(fo)
fo.location = (-4, -6, 4)
fo.rotation_euler = (math.radians(60), 0, math.radians(-35))

# ---------------------------------------------------------------- render settings
r = scene.render
if ENGINE == "cycles":
    r.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = SAMPLES
    scene.cycles.use_denoising = True
    try:
        scene.cycles.use_adaptive_sampling = True
    except AttributeError:
        pass
    r.use_persistent_data = True
else:
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
        try:
            r.engine = eng
            break
        except TypeError:
            pass
print("ENGINE", r.engine)
r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
r.fps = FPS
r.image_settings.file_format = "PNG"
try:
    scene.eevee.taa_render_samples = 24
except AttributeError:
    pass
scene.view_settings.view_transform = "Standard"
scene.view_settings.exposure = 0.15
scene.frame_start, scene.frame_end = 0, NF - 1

# ---------------------------------------------------------------- animation
lines = TL["lines"]


def line_at(t):
    for ln in lines:
        if ln["start"] <= t < ln["end"]:
            return ln
    return None


def mouth_at(who, f):
    for ln in lines:
        if ln["who"] == who:
            i = f - int(ln["start"] * FPS)
            if 0 <= i < len(ln["mouth"]):
                return ln["mouth"][i]
    return 0.0


def when(act):
    return next(ln for ln in lines if ln["act"] == act)


def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


SHOCK, HOP = when("shock"), when("hop")
PANIC_END = max(ln["end"] for ln in lines if ln["act"] == "panic")
HOP_T0, HOP_T1 = HOP["start"] + 0.15, HOP["start"] + 0.95
# where Pip sits: on top of Capy's head, in world space
bpy.context.view_layer.update()
SEAT = chead.matrix_world @ Vector((0, -0.05, 0.43))
ENTER_FROM = PIP_POS + Vector((-3.2, -0.6, 0))


def cam_at(t):
    # slow push in; a quick punch-in on Capy's line; settle wide for the ending
    base = Vector((0.0, -7.2, 1.7))
    zoom = 0.0
    calm = when("calm")
    zoom += 1.0 * smooth((t - calm["start"] + 0.2) / 0.35) * (1 - smooth((t - calm["end"] - 0.25) / 0.4))
    zoom += 0.7 * smooth((t - HOP["start"]) / 1.2)
    return (base + Vector((0.05 * zoom, zoom, 0.1 * zoom)),
            Vector((-0.1 + 0.05 * zoom, 0.1, 1.15 + 0.15 * zoom)))


frames = [STILL] if STILL is not None else range(NF)
for f in range(NF) if STILL is None else [STILL]:
    t = f / FPS
    ln = line_at(t)

    # camera
    cp, tp = cam_at(t)
    cam.location, target.location = cp, tp
    key(cam, "location", f=f)
    key(target, "location", f=f)
    for i, cl in enumerate(clouds):
        cl.location.x = [-3.5, 3.0, 0.2][i] + 0.06 * t * (1 + i * 0.3)
        key(cl, "location", f=f)

    # ---- Capy: breathing, blink, mouth, little head turn toward Pip when he talks
    br = 1 + 0.018 * math.sin(t * 2.1)
    cbody.scale = (1, 1, br)
    key(cbody, "scale", f=f)
    talking_capy = ln is not None and ln["who"] == "capy"
    look = 0.25 * smooth((t - when("calm")["start"] + 0.3) / 0.5)
    content = smooth((t - HOP_T1) / 0.4)
    chead.rotation_euler = Euler((math.radians(-4 * content), 0, -look * (1 - content)))
    key(chead, "rotation_euler", f=f)
    blink = 1.0
    for b0 in (2.2, 5.6, 9.1, 11.4):
        d = abs(t - b0)
        if d < 0.1:
            blink = d / 0.1
    eye_z = 0.045 * blink * (1 - 0.8 * content) + 0.006
    for e in capy_eyes:
        e.scale = (0.09, 0.09, eye_z)
        key(e, "scale", f=f)
    m = mouth_at("capy", f)
    capy_mouth.scale = (0.1 + 0.02 * m, 0.05, 0.008 + 0.06 * m)
    key(capy_mouth, "scale", f=f)

    # ---- Pip
    jaw = mouth_at("pip", f)
    pip_jaw.location = (0, -0.33, -0.14 - 0.1 * jaw)
    key(pip_jaw, "location", f=f)

    enter = smooth(t / 1.0)
    pos = ENTER_FROM.lerp(PIP_POS, enter)
    rot_z = math.radians(28)
    hop = 0.0
    squash = 1.0
    flap = 0.15
    eye_s = (1.0, 1.0)
    shake = 0.0
    if t < 1.0:                                   # running in
        hop = 0.22 * abs(math.sin(t * 16))
        squash = 1 + 0.12 * math.cos(t * 32)
        flap = 0.8 + 0.6 * math.sin(t * 40)
    elif t < PANIC_END + 0.2:                     # panic: bouncing + shaking + flapping
        hop = 0.18 * abs(math.sin(t * 13))
        squash = 1 + 0.1 * math.cos(t * 26)
        flap = 0.9 + 0.7 * math.sin(t * 38)
        shake = 0.18 * math.sin(t * 23)
        eye_s = (1.08, 1.08)
    elif t < SHOCK["start"] - 0.05:               # listening, calming down
        k = smooth((t - PANIC_END) / 0.5)
        hop = 0.0
        squash = 1 + 0.02 * math.sin(t * 5) * (1 - k)
        flap = 0.15 + 0.4 * (1 - k)
        eye_s = (1.0, 1.0)
    elif t < HOP_T0:                              # shock jump
        u = (t - SHOCK["start"] + 0.05) / 0.45
        hop = 0.55 * math.sin(math.pi * max(0, min(1, u)))
        squash = 1 + 0.25 * math.sin(math.pi * max(0, min(1, u)))
        flap = 1.3
        eye_s = (1.45, 1.45)
    if t >= HOP_T0:                               # hop onto Capy's head
        u = smooth((t - HOP_T0) / (HOP_T1 - HOP_T0))
        pos = PIP_POS.lerp(SEAT, u)
        hop = 1.4 * math.sin(math.pi * min(1, (t - HOP_T0) / (HOP_T1 - HOP_T0)))
        rot_z = math.radians(28 + 332 * u)       # little spin on the way up
        flap = 1.1 * (1 - u) + 0.1
        land = (t - HOP_T1)
        squash = 1 - 0.25 * math.exp(-land * 9) * math.sin(max(0, land) * 22) if land > 0 else 1.15
        content2 = smooth((t - HOP_T1 - 0.3) / 0.4)
        eye_s = (1.0, 1.0 - 0.85 * content2)
        if t > HOP_T1:                           # ride Capy's breathing
            pos = SEAT + Vector((0, 0, (br - 1) * 1.5))

    pip.location = pos + Vector((0, 0, hop))
    pip.rotation_euler = Euler((0, 0, rot_z + shake))
    key(pip, "location", "rotation_euler", f=f)
    pbody.scale = (1 / math.sqrt(squash), 1 / math.sqrt(squash), squash)
    key(pbody, "scale", f=f)
    for w, sx in pip_wings:
        w.rotation_euler = Euler((0, sx * -flap, 0))
        key(w, "rotation_euler", f=f)
    for e in pip_eyes:
        e.scale = (eye_s[0], 1, eye_s[1])
        key(e, "scale", f=f)
    # phone: in Pip's wing until the shock, then it falls flat on the grass
    if t < SHOCK["start"]:
        sq = pbody.scale
        held = (Matrix.Translation(pip.location) @ Euler((0, 0, rot_z + shake)).to_matrix().to_4x4()
                @ Matrix.Diagonal((sq[0], sq[1], sq[2], 1)) @ PHONE_LOCAL)
        phone.location = held.to_translation()
        phone.rotation_euler = held.to_euler()
    else:
        u = smooth((t - SHOCK["start"]) / 0.4)
        start = Matrix.Translation(PIP_POS) @ Euler((0, 0, math.radians(28))).to_matrix().to_4x4() @ PHONE_LOCAL
        p0 = start.to_translation()
        p1 = Vector((p0.x + 0.15, p0.y - 0.2, 0.03))
        phone.location = p0.lerp(p1, u) + Vector((0, 0, 0.25 * math.sin(math.pi * u)))
        e0 = start.to_euler()
        phone.rotation_euler = Euler((e0.x + (math.radians(90) - e0.x) * u, e0.y * (1 - u), e0.z + 0.6 * u))
    key(phone, "location", "rotation_euler", f=f)

os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "scene.blend"))
if STILL is not None:
    scene.frame_set(STILL)
    r.filepath = os.path.join(OUT, f"still_{STILL}.png")
    bpy.ops.render.render(write_still=True)
else:
    if RANGE:
        scene.frame_start, scene.frame_end = RANGE
    r.filepath = os.path.join(OUT, "frames", "")
    bpy.ops.render.render(animation=True)
