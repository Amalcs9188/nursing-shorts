"""Step 2 of the 3D video: render the talking nurse with Blender.

  blender -b --python nursing3d/render3d.py -- WORK_DIR [--start F] [--end F] [--engine eevee|cycles] [--samples N]

Reads WORK_DIR/timeline.json and writes WORK_DIR/frames/00001.jpg ...  (frames are 1-based).
A frame range lets many machines render parts of the same video at once.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Quaternion, Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import make_nurse as MN  # noqa: E402
import nurse3d as N3  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
WORK = os.path.abspath(argv[0])


def arg(name, default=None):
    return argv[argv.index(name) + 1] if name in argv else default


TL = json.load(open(os.path.join(WORK, "timeline.json")))
FPS = TL["fps"]
START = int(arg("--start", 1))
END = int(arg("--end", TL["frames"]))
ARM = [f"{b}.{s}" for b in ("upperarm01", "upperarm02", "lowerarm01", "lowerarm02") for s in "LR"]

SHOTS = {   # camera location, lens, shift_y, focus distance
    "close": ((0, -1.0, 1.36), 42, 0.065, 1.18),
    "wide": ((0, -1.8, 1.45), 40, 0.095, 2.0),
}


# ---------------------------------------------------------------- scene
bpy.ops.wm.read_homefile(use_empty=True)
MN.pro_room()
basemesh, rig = MN.build()
MN.dress_as_nurse(basemesh, rig)
rig.location = (0, 0.25, 0)
rig.rotation_euler = (0, 0, math.radians(-6))
for b in rig.pose.bones:
    b.rotation_mode = "QUATERNION"
bpy.context.view_layer.update()


def reset_arms():
    for n in ARM:
        rig.pose.bones[n].rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()


def capture(name):
    """Arm bone rotations for a named gesture (explain_r = right hand only, left hand relaxed)."""
    reset_arms()
    if name in ("explain_r", "explain_l"):
        active = "R" if name.endswith("r") else "L"
        MN.pose(rig, "explain", sides=(active,))
        MN.pose(rig, "idle", sides=("L" if active == "R" else "R",))
    else:
        MN.pose(rig, name)
    return {n: rig.pose.bones[n].rotation_quaternion.copy() for n in ARM}


POSE_Q = {n: capture(n) for n in ("idle", "explain", "explain_r", "explain_l")}
reset_arms()
for n, q in POSE_Q["idle"].items():
    rig.pose.bones[n].rotation_quaternion = q
bpy.context.view_layer.update()
MN.stethoscope(rig)          # drape it with the arms relaxed
N3.setup_render(arg("--engine", "eevee"), int(arg("--samples", "12")))
scene = bpy.context.scene
cam = scene.camera
r = scene.render
r.image_settings.file_format = "JPEG"
r.image_settings.quality = 93
r.resolution_percentage = int(arg("--percent", 100))     # e.g. 50 for a quick local preview
os.makedirs(os.path.join(WORK, "frames"), exist_ok=True)


# ---------------------------------------------------------------- animation helpers
def smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def pose_at(t):
    """Blend from the previous gesture to the current one over 0.45 s."""
    prev, cur, since = "idle", "idle", 99.0
    for at, name in TL["poses"]:
        if at <= t:
            prev, cur, since = cur, name, t - at
    w = smooth(since / 0.45)
    a, b = POSE_Q[prev], POSE_Q[cur]
    # gentle "talking hands" drift so held gestures stay alive
    wob = 0.035 * math.sin(t * 2.1) if cur != "idle" else 0.0
    out = {}
    for n in ARM:
        q = a[n].slerp(b[n], w)
        if wob and n.startswith("lowerarm01"):
            q = q @ Quaternion((1, 0, 0), wob * (1 if n.endswith("L") else -1))
        out[n] = q
    return out


def blink_at(t):
    for b in TL["blinks"]:
        d = t - b
        if 0 <= d < 0.16:
            return 1 - abs(d - 0.08) / 0.08
    return 0.0


def nod_at(t):
    v = 0.0
    for n in TL["nods"]:
        d = t - n
        if 0 <= d < 0.6:
            v += math.sin(d / 0.6 * math.pi) * (1 - d / 0.6)
    return v


def shot_at(t):
    kind, since, drop = "close", t, 0.0
    for at, k, d in TL["shots"]:
        if at <= t:
            kind, since, drop = k, t - at, d
    return kind, since, drop


def world_rotate(name, axis, angle):
    """Rotate a pose bone about an armature-space axis through its own head."""
    pb = rig.pose.bones[name]
    m = pb.matrix.copy()
    h = m.translation.copy()
    pb.matrix = Matrix.Translation(h) @ Matrix.Rotation(angle, 4, axis) @ Matrix.Translation(-h) @ m
    bpy.context.view_layer.update()


def local_rot(name, axis, deg):
    rig.pose.bones[name].rotation_quaternion = Quaternion(Vector(axis), math.radians(deg))


HEAD_BONES = ["neck01", "neck02", "head"]


def apply(frame):
    t = (frame - 1) / FPS
    i = min(frame - 1, len(TL["mouth"]) - 1)
    # arms
    for n, q in pose_at(t).items():
        rig.pose.bones[n].rotation_quaternion = q
    # face: jaw for speech, upper lids for blinks
    local_rot("jaw", (1, 0, 0), 11 * TL["mouth"][i])
    bl = blink_at(t)
    for s in "LR":
        local_rot(f"orbicularis03.{s}", (1, 0, 0), -32 * bl)
    # head: slow sway + small nods on each new point
    for n in HEAD_BONES:
        rig.pose.bones[n].rotation_quaternion = (1, 0, 0, 0)
    bpy.context.view_layer.update()
    world_rotate("head", Vector((1, 0, 0)), math.radians(-5 * nod_at(t) + 1.2 * math.sin(t * 0.9)))
    world_rotate("head", Vector((0, 0, 1)), math.radians(2.5 * math.sin(t * 0.55)))
    world_rotate("neck02", Vector((0, 1, 0)), math.radians(1.5 * math.sin(t * 0.7 + 1)))
    # whole body: breathing sway
    rig.rotation_euler = (0, 0, math.radians(-6 + 1.2 * math.sin(t * 0.45)))
    rig.location = (0, 0.25, 0.004 * math.sin(t * 1.6))
    # camera: cut per scene, slow push-in during the shot
    kind, since, drop = shot_at(t)
    (x, y, z), lens, shift, focus = SHOTS[kind]
    push = min(since, 12) * 0.012
    cam.location = (x + 0.02 * math.sin(t * 0.3), y + push, z)
    cam.data.lens, cam.data.shift_y = lens, shift + drop
    cam.data.dof.focus_distance = focus - push
    bpy.context.view_layer.update()


for f in range(START, END + 1):
    scene.frame_set(f)
    apply(f)
    r.filepath = os.path.join(WORK, "frames", f"{f:05}.jpg")
    bpy.ops.render.render(write_still=True)
    print(f"FRAME {f}/{END}", flush=True)
print("DONE", START, END)
