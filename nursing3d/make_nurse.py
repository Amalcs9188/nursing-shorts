"""Build the semi-realistic (Pixar-style) male nurse with MPFB (MakeHuman for Blender, CC0 assets)
and save him to nursing3d/nurse.blend, so render servers only need to open that file.

  blender -b --python nursing3d/make_nurse.py -- [--still out.png] [--engine eevee|cycles] [--save]
"""
import math
import os
import sys

import bpy
from mathutils import Euler, Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import nurse3d as N3  # noqa: E402  (room, lights, camera, materials)

from bl_ext.user_default.mpfb.services.humanservice import HumanService  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []


def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


# ---------------------------------------------------------------- the nurse's look
PHENOTYPE = {
    "gender": 1.0, "age": 0.45, "muscle": 0.55, "weight": 0.5, "proportions": 0.75, "height": 0.55,
    "cupsize": 0.5, "firmness": 0.5,
    "race": {"asian": 0.35, "caucasian": 0.45, "african": 0.2},
}
# Pixar-style: slightly bigger head and eyes, rounder, friendlier face
STYLE_TARGETS = [
    ("head-scale-vert-incr", 0.25), ("head-scale-horiz-incr", 0.2), ("head-scale-depth-incr", 0.15),
    ("head-round", 0.35),
    ("l-eye-scale-incr", 0.45), ("r-eye-scale-incr", 0.45),
    ("mouth-corner-puller", 0.85),          # warm, friendly smile
]


def human_info():
    hi = HumanService._create_default_human_info_dict()
    hi["phenotype"] = PHENOTYPE
    hi["rig"] = "default"
    hi["eyes"] = "high-poly/high-poly.mhclo"
    hi["eyebrows"] = "eyebrow001/eyebrow001.mhclo"
    hi["eyelashes"] = "eyelashes01/eyelashes01.mhclo"
    hi["teeth"] = "teeth_base/teeth_base.mhclo"
    hi["tongue"] = "tongue01/tongue01.mhclo"
    hi["hair"] = "short02/short02.mhclo"
    hi["clothes"] = ["male_casualsuit06/male_casualsuit06.mhclo", "shoes02/shoes02.mhclo"]
    hi["skin_mhmat"] = "young_asian_male/young_asian_male.mhmat"
    hi["skin_material_type"] = "ENHANCED_SSS"
    hi["eyes_material_type"] = "MAKESKIN"
    hi["targets"] = [{"target": t, "value": v} for t, v in STYLE_TARGETS]
    hi["alternative_materials"] = {}
    hi["name"] = "Nurse"
    return hi


def build():
    settings = HumanService.get_default_deserialization_settings()
    settings["subdiv_levels"] = 1
    basemesh = HumanService.deserialize_from_dict(human_info(), settings)
    rig = basemesh.parent
    return basemesh, rig


ASSETS = os.path.join(bpy.utils.extension_path_user("bl_ext.user_default.mpfb"), "data")


def scrub_material():
    """Teal scrubs that keep the outfit's real fabric folds (normal map) and shading (AO, texture)."""
    d = os.path.join(ASSETS, "clothes", "male_casualsuit06")
    m = bpy.data.materials.new("scrubs")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.85

    def img(name, non_color=False):
        n = nt.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(d, name))
        if non_color:
            n.image.colorspace_settings.name = "Non-Color"
        return n

    diff, ao, nrm = img("male_casualsuit06_diffuse.png"), img("male_casualsuit06_ao.png", True), img("male_casualsuit06_normal.png", True)
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    nt.links.new(diff.outputs["Color"], bw.inputs["Color"])
    # fabric detail: brightness of the original texture, lifted so white shirt -> full teal
    lift = nt.nodes.new("ShaderNodeMath"); lift.operation = "MULTIPLY_ADD"
    lift.inputs[1].default_value = 0.0; lift.inputs[2].default_value = 1.0   # ignore the T-shirt print
    nt.links.new(bw.outputs["Val"], lift.inputs[0])
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"; mix.blend_type = "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    mix.inputs[6].default_value = (*N3.hexc(N3.SCRUB), 1)
    nt.links.new(lift.outputs["Value"], mix.inputs[7])
    mix2 = nt.nodes.new("ShaderNodeMix"); mix2.data_type = "RGBA"; mix2.blend_type = "MULTIPLY"
    mix2.inputs["Factor"].default_value = 0.8
    nt.links.new(mix.outputs[2], mix2.inputs[6])
    nt.links.new(ao.outputs["Color"], mix2.inputs[7])
    nt.links.new(mix2.outputs[2], bsdf.inputs["Base Color"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nt.links.new(nrm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def bone_world(rig, name):
    return rig.matrix_world @ rig.data.bones[name].head_local


def attach(obj, rig, bone):
    """Parent obj to a bone without moving it."""
    bpy.context.view_layer.update()
    mw = obj.matrix_world.copy()
    obj.parent = rig
    obj.parent_type = "BONE"
    obj.parent_bone = bone
    obj.matrix_world = mw


def dress_as_nurse(basemesh, rig):
    """Teal scrubs, white shoes, a stethoscope round the neck and an ID badge."""
    scrub = scrub_material()
    for o in bpy.data.objects:
        n = o.name.lower()
        if "casualsuit" in n:
            o.data.materials.clear()
            o.data.materials.append(scrub)
        if "shoes" in n:
            o.data.materials.clear()
            o.data.materials.append(N3.mat("shoe", "f2f2f2", 0.5))
    bpy.context.view_layer.update()
    return scrub


def surface_y(x, z, skip=()):
    """Front surface (smallest y) of the body/clothes at world (x, z), by casting a ray from the camera side."""
    dg = bpy.context.evaluated_depsgraph_get()
    origin = Vector((x, -3.0, z))
    while True:
        hit, loc, _n, _i, obj, _m = bpy.context.scene.ray_cast(dg, origin, Vector((0, 1, 0)))
        if not hit:
            return None
        if obj.name in skip:
            origin = loc + Vector((0, 0.001, 0))
            continue
        return loc.y


def curve_tube(name, pts, radius, material):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = radius
    cu.bevel_resolution = 4
    sp = cu.splines.new("NURBS")
    sp.points.add(len(pts) - 1)
    for p, co in zip(sp.points, pts):
        p.co = (*co, 1)
    sp.order_u = 3
    sp.use_endpoint_u = True
    ob = bpy.data.objects.new(name, cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(material)
    return ob


def stethoscope(rig):
    """Stethoscope draped round the neck, its two tubes lying ON the scrubs (traced with rays), plus an ID badge."""
    bpy.context.view_layer.update()
    neck = next(b.name for b in rig.data.bones if b.name.startswith("neck"))
    nw = rig.matrix_world @ rig.pose.bones[neck].head
    nz, ny = nw.z, nw.y
    steth, metal = N3.mat("steth", "2a2d34", 0.35), N3.mat("metal", "c9ced6", 0.2, metal=1.0)
    parts = []
    off = 0.012
    ends = {}
    for sx in (-1, 1):
        pts = []
        # from behind the neck, over the collar, down the chest
        for dz, dx in [(-0.005, 0.068), (-0.05, 0.09), (-0.11, 0.095), (-0.17, 0.09), (-0.23, 0.08), (-0.28, 0.075)]:
            x, z = dx * sx, nz + dz
            y = surface_y(x, z)
            if y is None or y > ny + 0.02:          # ray missed the body: hug the previous point
                y = pts[-1][1] + off if pts else ny - 0.08
            pts.append((x, y - off, z))
        # back half of the loop, behind the neck
        pts.insert(0, (0.05 * sx, ny + 0.01, nz + 0.0))
        parts.append(curve_tube("steth_tube", pts, 0.0055, steth))
        ends[sx] = pts[-1]
    back = curve_tube("steth_back", [(-0.05, ny + 0.01, nz), (0, ny + 0.06, nz + 0.005), (0.05, ny + 0.01, nz)], 0.0055, steth)
    parts.append(back)
    bx, by, bz = ends[1]
    parts.append(N3.ball("steth_bell", (bx, by - 0.006, bz - 0.015), (0.02, 0.008, 0.02), metal))
    ex, ey, ez = ends[-1]
    parts.append(N3.ball("steth_ear", (ex, ey - 0.004, ez - 0.01), (0.009, 0.009, 0.009), metal))
    # ID badge clipped to the left chest (viewer's right side is the nurse's left)
    x, z = -0.12, nz - 0.2
    y = (surface_y(x, z) or -0.12) - 0.006
    parts.append(N3.box("badge", (x, y, z), (0.028, 0.003, 0.038), N3.mat("white", "ffffff", 0.35), bevel=0.3))
    parts.append(N3.box("badge_stripe", (x, y - 0.004, z + 0.022), (0.028, 0.0015, 0.008), N3.mat("scrub_d", N3.SCRUB_D, 0.75), bevel=0.2))
    parts.append(N3.box("badge_photo", (x - 0.01, y - 0.004, z - 0.006), (0.009, 0.0015, 0.011), N3.mat("photo", "9fb3c8", 0.6), bevel=0.2))
    chest = "spine01" if "spine01" in rig.data.bones else neck
    for o in parts:
        attach(o, rig, chest)


def pro_room():
    """Calm, realistic ward background (soft-focus behind the nurse)."""
    M = dict(
        wall=N3.mat("wall", "cfdcda", 0.85), panel=N3.mat("panel", "c3d3d1", 0.7), rail=N3.mat("rail", "a9805a", 0.5),
        floor=N3.mat("floor", "cfc8bd", 0.35), white=N3.mat("cab", "f5f6f6", 0.4), grey=N3.mat("grey", "8d969c", 0.3, metal=1.0),
        frame=N3.mat("frame", "f2f2f2", 0.4), glass=N3.mat("glass", "dff1ff", 0.1, emit=1.1),
        dark=N3.mat("dark", "1d2226", 0.4), screen=N3.mat("screen", "0b1a17", 0.2, emit=0.4), wave=N3.mat("wave", "36e0a0", 0.3, emit=3.0),
        pole=N3.mat("pole", "c9ced6", 0.25, metal=1.0), bag=N3.mat("bag", "eef7ff", 0.1), leaf=N3.mat("leaf", "4f7f55", 0.6),
        pot=N3.mat("pot", "e8e4dc", 0.5),
    )
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(M["floor"])
    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 2.6, 0), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(M["wall"])
    N3.box("panel", (0, 2.585, 0.45), (8, 0.01, 0.45), M["panel"])
    N3.box("rail", (0, 2.55, 0.92), (8, 0.04, 0.035), M["rail"], bevel=0.3)
    # big window on the right, daylight glow
    N3.box("win_frame", (1.15, 2.58, 1.75), (0.75, 0.03, 0.75), M["frame"], bevel=0.05)
    N3.box("win_glass", (1.15, 2.55, 1.75), (0.68, 0.01, 0.68), M["glass"])
    N3.box("win_bar", (1.15, 2.53, 1.75), (0.015, 0.012, 0.68), M["frame"])
    N3.box("win_bar2", (1.15, 2.53, 1.75), (0.68, 0.012, 0.015), M["frame"])
    # tall supply cabinet on the left
    N3.box("cabinet", (-1.0, 2.35, 1.1), (0.45, 0.22, 1.1), M["white"], bevel=0.03)
    for dz in (0.7, 1.55):
        N3.box("handle", (-0.6, 2.12, dz), (0.01, 0.015, 0.12), M["grey"], bevel=0.3)
    N3.box("cab_gap", (-1.0, 2.125, 1.1), (0.004, 0.005, 1.08), M["panel"])
    # patient monitor on a wall arm
    N3.box("mon_arm", (-0.35, 2.5, 1.95), (0.03, 0.12, 0.03), M["grey"])
    N3.box("monitor", (-0.35, 2.36, 1.95), (0.24, 0.04, 0.17), M["dark"], bevel=0.08)
    N3.box("mon_screen", (-0.35, 2.315, 1.95), (0.21, 0.005, 0.145), M["screen"])
    for i, dz in enumerate((0.07, 0.0, -0.07)):
        pts = [(-0.53 + k * 0.03, 2.305, 1.95 + dz + (0.03 if k % 6 == 3 else 0) * (1 if i != 1 else 0.6)) for k in range(13)]
        curve_tube("wave", pts, 0.003, M["wave"])
    # IV stand on the right, in front of the window
    N3.tube("iv_pole", (0.6, 1.5, 0.02), (0.6, 1.5, 1.95), 0.012, M["pole"])
    N3.tube("iv_arm", (0.5, 1.5, 1.92), (0.7, 1.5, 1.92), 0.009, M["pole"])
    N3.box("iv_bag", (0.53, 1.5, 1.72), (0.06, 0.02, 0.11), M["bag"], bevel=0.6)
    # a real-looking plant near the cabinet
    N3.tube("pot", (-0.45, 2.2, 0.0), (-0.45, 2.2, 0.35), 0.14, M["pot"])
    import random
    rnd = random.Random(4)
    for k in range(22):
        a = rnd.uniform(0, math.tau); h = rnd.uniform(0.35, 1.0)
        tip = (-0.45 + math.cos(a) * rnd.uniform(0.12, 0.3), 2.2 + math.sin(a) * 0.15, 0.35 + h)
        N3.ball("leaf", tip, (0.07, 0.02, 0.035), M["leaf"])
        N3.tube("stem", (-0.45, 2.2, 0.35), tip, 0.004, M["leaf"])


def frame_camera(rig):
    """Chest-up portrait: face in the upper third, room for captions below."""
    cam = bpy.context.scene.camera
    cam.location = (0, -1.0, 1.36)
    cam.data.lens = 42
    cam.data.shift_y = 0.0
    cam.data.dof.focus_distance = 1.18
    cam.data.dof.aperture_fstop = 2.0


def aim(rig, bone, direction):
    """Point a pose bone (its Y axis) along a direction given in the rig's own space."""
    pb = rig.pose.bones[bone]
    cur = pb.matrix.copy()
    q = cur.col[1].xyz.normalized().rotation_difference(Vector(direction).normalized())
    pb.matrix = Matrix.Translation(cur.translation) @ (q.to_matrix() @ cur.to_3x3()).to_4x4()
    bpy.context.view_layer.update()


# arm directions per pose, for the LEFT arm (+X); the right arm mirrors X.  The nurse faces -Y.
POSES = {
    "idle":    {"upperarm01": (0.17, 0.03, -1), "upperarm02": (0.17, 0.03, -1),
                "lowerarm01": (0.07, -0.22, -1), "lowerarm02": (0.07, -0.22, -1)},
    "explain": {"upperarm01": (0.2, -0.32, -1), "upperarm02": (0.2, -0.32, -1),
                "lowerarm01": (-0.25, -0.8, 0.55), "lowerarm02": (-0.25, -0.8, 0.55)},
    "open":    {"upperarm01": (0.35, -0.25, -1), "upperarm02": (0.35, -0.25, -1),
                "lowerarm01": (0.2, -0.9, 0.35), "lowerarm02": (0.2, -0.9, 0.35)},
}


def pose(rig, name="idle", sides=("L", "R")):
    pb = rig.pose.bones
    for b in pb:
        b.rotation_mode = "QUATERNION"
    for side in sides:
        sgn = 1 if side == "L" else -1
        for bone, (x, y, z) in POSES[name].items():
            aim(rig, f"{bone}.{side}", (x * sgn, y, z))


def describe(rig):
    names = [b.name for b in rig.data.bones]
    print("BONES", len(names), names[:60])


if __name__ == "__main__":
    # empty scene but keep user preferences, so the MPFB add-on stays enabled
    bpy.ops.wm.read_homefile(use_empty=True)
    pro_room()
    basemesh, rig = build()
    dress_as_nurse(basemesh, rig)
    rig.location = (0, 0.25, 0)
    rig.rotation_euler = Euler((0, 0, math.radians(-6)))
    pose(rig, arg("--pose", "idle"))
    stethoscope(rig)
    N3.setup_render(arg("--engine", "eevee"), int(arg("--samples", "16")))
    frame_camera(rig)
    if "--save" in argv:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(HERE, "nurse.blend"))
    out = os.path.abspath(arg("--still", "nurse_still.png"))
    bpy.context.scene.render.filepath = out
    bpy.ops.render.render(write_still=True)
    print("SAVED", out)
