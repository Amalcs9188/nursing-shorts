"""3D male nurse + ward room, built from code in Blender.

Preview a still:
  blender -b --python nursing3d/nurse3d.py -- --still out.png [--pose wave] [--engine cycles|eevee]
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


# ---------------------------------------------------------------- helpers
_mats = {}


def hexc(h):
    h = h.lstrip("#")
    out = []
    for i in (0, 2, 4):
        c = int(h[i:i + 2], 16) / 255
        out.append(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def mat(name, hexcol, rough=0.55, sss=0.0, metal=0.0, emit=0.0):
    if name in _mats:
        return _mats[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    rgb = hexc(hexcol)
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if sss and "Subsurface Weight" in b.inputs:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.6, 0.25, 0.15)
    if emit:
        b.inputs["Emission Color"].default_value = (*rgb, 1)
        b.inputs["Emission Strength"].default_value = emit
    _mats[name] = m
    return m


def _finish(o, name, loc, scale, material, parent, rot=None):
    o.name = name
    o.scale = scale
    o.location = loc
    if rot:
        o.rotation_euler = rot
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def ball(name, loc, scale, material, parent=None, rot=None, seg=40):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=seg, ring_count=seg // 2)
    bpy.ops.object.shade_smooth()
    return _finish(bpy.context.active_object, name, loc, scale, material, parent, rot)


def box(name, loc, scale, material, parent=None, bevel=0.5, rot=None):
    bpy.ops.mesh.primitive_cube_add(size=2)
    o = bpy.context.active_object
    m = o.modifiers.new("bevel", "BEVEL")
    m.width, m.segments, m.limit_method = bevel, 8, "NONE"
    bpy.ops.object.shade_smooth()
    return _finish(o, name, loc, scale, material, parent, rot)


def tube(name, a, b, r, material, parent=None):
    """Cylinder from point a to point b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=d.length, vertices=24)
    bpy.ops.object.shade_smooth()
    o = bpy.context.active_object
    o.location = (a + b) / 2
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    o.name = name
    o.data.materials.append(material)
    if parent:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), rot=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(o)
    o.location, o.rotation_euler = loc, rot
    if parent:
        o.parent = parent
    return o


# ---------------------------------------------------------------- nurse
SKIN, SKIN_D = "e8b48f", "d39a74"
SCRUB, SCRUB_D = "2fa39a", "1f7d76"
HAIR = "3b2a20"

# arm poses in degrees: (raise forward, raise out to the side, elbow bend) for (right arm, left arm)
POSES = {
    "idle":    ((0, 9, -12), (0, 9, -12)),
    "explain": ((-28, 16, -70), (-28, 16, -70)),
    "point":   ((-25, 115, -8), (0, 9, -12)),
    "wave":    ((-5, 125, -55), (0, 9, -12)),
    "think":   ((-45, 18, -135), (-30, 10, -85)),
    "thumbs":  ((-35, 18, -95), (0, 9, -12)),
    "stop":    ((-85, 8, -15), (0, 9, -12)),
}


def build_nurse(root_loc=(0, 0, 0)):
    M = dict(
        skin=mat("skin", SKIN, 0.5, sss=0.15), skin_d=mat("skin_d", SKIN_D, 0.5),
        scrub=mat("scrub", SCRUB, 0.75), scrub_d=mat("scrub_d", SCRUB_D, 0.75),
        hair=mat("hair", HAIR, 0.6), white=mat("white", "ffffff", 0.35), black=mat("black", "1b1718", 0.25),
        mouth=mat("mouth", "4a1820", 0.6), red=mat("red", "e23b3b", 0.5), shoe=mat("shoe", "f2f2f2", 0.5),
        sole=mat("sole", "9aa3ad", 0.6), steth=mat("steth", "2a2d34", 0.35), metal=mat("metal", "c9ced6", 0.2, metal=1.0),
        cheek=mat("cheek", "f19a94", 0.6), brow=mat("brow", "2e2019", 0.6),
    )
    N = {}
    root = empty("Nurse", root_loc)
    N["root"] = root
    body = empty("Body", parent=root)            # breathing / bob
    N["body"] = body

    # legs and shoes
    for sx in (-1, 1):
        ball("leg", (0.1 * sx, 0, 0.4), (0.1, 0.1, 0.36), M["scrub"], body)
        box("shoe", (0.1 * sx, -0.04, 0.05), (0.075, 0.13, 0.05), M["shoe"], body, bevel=0.8)
        box("sole", (0.1 * sx, -0.04, 0.012), (0.078, 0.133, 0.014), M["sole"], body, bevel=0.6)
    # torso (scrub top), slightly wider at the shoulders
    box("torso", (0, 0, 0.97), (0.255, 0.155, 0.31), M["scrub"], body, bevel=0.45)
    box("waist", (0, 0, 0.7), (0.235, 0.145, 0.06), M["scrub_d"], body, bevel=0.6)
    # V-neck
    bpy.ops.mesh.primitive_cone_add(vertices=3, radius1=0.09, depth=0.01)
    v = bpy.context.active_object
    _finish(v, "vneck", (0, -0.148, 1.2), (1, 1, 1), M["skin"], body, rot=Euler((math.radians(90), 0, math.radians(180))))
    v.scale = (0.85, 1.3, 1)
    # pocket with a red cross
    box("pocket", (0.13, -0.151, 1.06), (0.07, 0.006, 0.07), M["scrub_d"], body, bevel=0.4)
    box("cross_v", (0.13, -0.16, 1.065), (0.012, 0.004, 0.035), M["red"], body, bevel=0.3)
    box("cross_h", (0.13, -0.16, 1.065), (0.035, 0.004, 0.012), M["red"], body, bevel=0.3)
    # ID badge
    box("badge", (-0.14, -0.153, 1.04), (0.045, 0.005, 0.06), M["white"], body, bevel=0.3)
    box("badge_stripe", (-0.14, -0.159, 1.075), (0.045, 0.002, 0.012), M["scrub_d"], body, bevel=0.2)
    # neck
    tube("neck", (0, 0, 1.24), (0, 0, 1.36), 0.06, M["skin"], body)
    # stethoscope around the neck, ends hanging down the front
    bpy.ops.mesh.primitive_torus_add(major_radius=0.11, minor_radius=0.012, major_segments=48, minor_segments=12)
    t = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    _finish(t, "steth_ring", (0, 0.0, 1.27), (1.05, 1.15, 1), M["steth"], body, rot=Euler((math.radians(-8), 0, 0)))
    for sx in (-1, 1):
        tube("steth_tube", (0.09 * sx, -0.115, 1.255), (0.085 * sx, -0.158, 1.06), 0.011, M["steth"], body)
    ball("steth_bell", (0.085, -0.163, 1.04), (0.03, 0.012, 0.03), M["metal"], body)
    ball("steth_ear", (-0.085, -0.163, 1.05), (0.016, 0.016, 0.016), M["metal"], body)

    # head
    head = empty("Head", (0, 0, 1.36), parent=body)
    N["head"] = head
    ball("head", (0, 0, 0.18), (0.19, 0.18, 0.205), M["skin"], head)
    for sx in (-1, 1):
        ball("ear", (0.19 * sx, 0.0, 0.17), (0.035, 0.025, 0.05), M["skin"], head)
        ball("cheek", (0.105 * sx, -0.145, 0.12), (0.035, 0.012, 0.022), M["cheek"], head)
    ball("nose", (0, -0.185, 0.145), (0.024, 0.02, 0.026), M["skin_d"], head)
    # hair: a cap sitting a little back, a side part and a soft quiff
    ball("hair_cap", (0, 0.035, 0.225), (0.205, 0.195, 0.165), M["hair"], head)
    ball("hair_quiff", (0.04, -0.105, 0.33), (0.13, 0.075, 0.06), M["hair"], head, rot=Euler((0, math.radians(-8), 0)))
    ball("hair_side", (-0.11, -0.1, 0.3), (0.08, 0.06, 0.045), M["hair"], head)
    for sx in (-1, 1):
        box("sideburn", (0.183 * sx, -0.03, 0.2), (0.012, 0.03, 0.05), M["hair"], head, bevel=0.6)
    # eyes
    N["eyes"] = []
    for sx in (-1, 1):
        e = empty("eye", (0.068 * sx, -0.158, 0.2), parent=head)
        ball("eye_white", (0, 0, 0), (0.038, 0.018, 0.046), M["white"], e)
        ball("pupil", (0, -0.016, -0.004), (0.024, 0.01, 0.03), M["black"], e)
        ball("shine", (0.009, -0.026, 0.012), (0.007, 0.004, 0.007), M["white"], e)
        N["eyes"].append(e)
        box("brow", (0.068 * sx, -0.172, 0.268), (0.038, 0.008, 0.009), M["brow"], head, bevel=0.8,
            rot=Euler((0, math.radians(-8 * sx), 0)))
    # mouth: scaled open by the lip sync
    N["mouth"] = ball("mouth", (0, -0.172, 0.085), (0.045, 0.012, 0.01), M["mouth"], head)
    ball("smile_l", (-0.044, -0.17, 0.094), (0.008, 0.006, 0.006), M["mouth"], head)
    ball("smile_r", (0.044, -0.17, 0.094), (0.008, 0.006, 0.006), M["mouth"], head)

    # arms: shoulder pivot -> upper arm (short sleeve) -> elbow pivot -> forearm -> hand
    N["arms"] = []
    for sx in (1, -1):                 # right arm first (viewer's left), then left
        sh = empty("shoulder", (0.25 * -sx, 0, 1.2), parent=body)
        ball("sleeve", (0, 0, -0.1), (0.075, 0.075, 0.12), M["scrub"], sh)
        tube("upper_arm", (0, 0, -0.1), (0, 0, -0.24), 0.048, M["skin"], sh)
        el = empty("elbow", (0, 0, -0.25), parent=sh)
        tube("forearm", (0, 0, 0), (0, 0, -0.2), 0.044, M["skin"], el)
        ball("hand", (0, -0.005, -0.245), (0.05, 0.035, 0.06), M["skin"], el)
        ball("thumb", (0.035 * sx, -0.02, -0.22), (0.016, 0.016, 0.03), M["skin"], el)
        N["arms"].append((sh, el, sx))
    return N


def set_pose(N, name):
    for (sh, el, sx), (fwd, out, bend) in zip(N["arms"], POSES[name]):
        # +Y rotation swings the right arm (at -X) outward; the left arm mirrors it
        sh.rotation_euler = Euler((math.radians(fwd), math.radians(out * sx), 0))
        el.rotation_euler = Euler((math.radians(bend), 0, 0))


# ---------------------------------------------------------------- ward room
def build_room():
    M = dict(
        wall=mat("wall", "cfe6e2", 0.9), floor=mat("floor", "e9d8bf", 0.6), skirting=mat("skirting", "ffffff", 0.5),
        frame=mat("frame", "ffffff", 0.4), glass=mat("glass", "cfeaff", 0.2, emit=0.15),
        pot=mat("pot", "e7845c", 0.6), leaf=mat("leaf", "4caf50", 0.6), red=mat("red2", "e23b3b", 0.5),
        poster=mat("poster", "ffffff", 0.6), pole=mat("pole", "c9ced6", 0.25, metal=1.0),
        bag=mat("bag", "e9f6ff", 0.15), curtain=mat("curtain", "8fd0e8", 0.85), bed=mat("bed", "ffffff", 0.5),
        bed_d=mat("bed_d", "b8c4cf", 0.4),
    )
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(M["floor"])
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 2.2, 0), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(M["wall"])
    box("skirting", (0, 2.18, 0.06), (8, 0.02, 0.06), M["skirting"], bevel=0.2)
    # window on the right with soft daylight
    box("win_frame", (0.8, 2.17, 2.05), (0.6, 0.03, 0.55), M["frame"], bevel=0.15)
    box("win_glass", (0.8, 2.14, 2.05), (0.52, 0.01, 0.47), M["glass"], bevel=0.05)
    box("win_bar", (0.8, 2.12, 2.05), (0.02, 0.012, 0.47), M["frame"], bevel=0.3)
    # first-aid poster on the left
    box("poster", (-0.75, 2.17, 1.95), (0.32, 0.015, 0.42), M["poster"], bevel=0.1)
    box("p_cross_v", (-0.75, 2.15, 2.05), (0.05, 0.01, 0.15), M["red"], bevel=0.3)
    box("p_cross_h", (-0.75, 2.15, 2.05), (0.15, 0.01, 0.05), M["red"], bevel=0.3)
    for i in range(3):
        box("p_line", (-0.75, 2.15, 1.75 - i * 0.08), (0.22 - i * 0.04, 0.008, 0.012), M["leaf"], bevel=0.4)
    # IV stand on the right
    tube("iv_pole", (0.62, 1.3, 0.02), (0.62, 1.3, 1.85), 0.014, M["pole"])
    tube("iv_arm", (0.52, 1.3, 1.82), (0.72, 1.3, 1.82), 0.01, M["pole"])
    box("iv_bag", (0.55, 1.3, 1.62), (0.07, 0.025, 0.12), M["bag"], bevel=0.7)
    for a in range(5):
        ang = a / 5 * math.tau
        tube("iv_foot", (0.62, 1.3, 0.03), (0.62 + 0.22 * math.cos(ang), 1.3 + 0.22 * math.sin(ang), 0.03), 0.012, M["pole"])
    # plant on the left
    tube("pot", (-0.7, 1.4, 0.6), (-0.7, 1.4, 0.92), 0.16, M["pot"])
    box("shelf", (-0.7, 1.4, 0.3), (0.3, 0.25, 0.3), M["frame"], bevel=0.15)
    for dx, dz, r in [(0, 0.55, 0.22), (-0.12, 0.45, 0.16), (0.13, 0.46, 0.17), (0.02, 0.72, 0.14)]:
        ball("leaf", (-0.7 + dx, 1.4, dz + 0.6), (r, r, r * 1.1), M["leaf"])
    # privacy curtain edge on the far left
    box("curtain", (-1.25, 1.7, 1.2), (0.18, 0.5, 1.2), M["curtain"], bevel=0.3)


# ---------------------------------------------------------------- camera, light, render
def setup_render(engine="cycles", samples=16):
    scene = bpy.context.scene
    world = bpy.data.worlds.new("world")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (*hexc("f4fbff"), 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35

    cam_data = bpy.data.cameras.new("cam")
    # waist-up shot: nurse in the lower half, room for text and tables above him
    cam_data.lens = 40
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = 36
    cam_data.shift_y = 0.12
    cam_data.dof.use_dof = True
    cam_data.dof.focus_distance = 2.05
    cam_data.dof.aperture_fstop = 1.6
    cam = bpy.data.objects.new("cam", cam_data)
    scene.collection.objects.link(cam)
    scene.camera = cam
    cam.location = (0, -1.8, 1.45)
    cam.rotation_euler = (math.radians(90), 0, 0)

    key = bpy.data.lights.new("key", "AREA")
    key.energy, key.size = 110, 2.5
    k = bpy.data.objects.new("key", key)
    scene.collection.objects.link(k)
    k.location = (-2.0, -2.5, 3.0)
    k.rotation_euler = Euler((math.radians(50), 0, math.radians(-38)))
    fill = bpy.data.lights.new("fill", "AREA")
    fill.energy, fill.size = 50, 4
    fo = bpy.data.objects.new("fill", fill)
    scene.collection.objects.link(fo)
    fo.location = (2.5, -2.0, 1.8)
    fo.rotation_euler = Euler((math.radians(70), 0, math.radians(50)))
    rim = bpy.data.lights.new("rim", "AREA")
    rim.energy, rim.size = 90, 1.5
    ro = bpy.data.objects.new("rim", rim)
    scene.collection.objects.link(ro)
    ro.location = (0.5, 1.5, 2.6)
    ro.rotation_euler = Euler((math.radians(-50), 0, math.radians(170)))

    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 1080, 1920, 100
    r.fps = 30
    if engine == "cycles":
        r.engine = "CYCLES"
        scene.cycles.device = "CPU"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = True
    else:
        for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                r.engine = eng
                break
            except TypeError:
                pass
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.exposure = 0.0
    return cam


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build_room()
    N = build_nurse((0, 0.25, 0))
    set_pose(N, arg("--pose", "wave"))
    N["root"].rotation_euler = (0, 0, math.radians(-8))
    setup_render(arg("--engine", "cycles"), int(arg("--samples", "16")))
    out = os.path.abspath(arg("--still", "nurse_still.png"))
    bpy.context.scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("SAVED", out)
