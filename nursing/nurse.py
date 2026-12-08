"""A cartoon nurse drawn in code, in the paper-cutout style (white border + shadow).

draw(pose, mouth, blink, t) -> RGBA image (400 x 640 at scale 1).
Poses: idle, point, explain, wave, stop, think, thumbs, shocked.
mouth: 0 (closed smile) .. 1 (wide open), blink: True for closed eyes.
"""
import math

from PIL import Image, ImageDraw

CW, CH = 560, 640
OX = 80                                   # drawing is shifted right so raised hands fit
SKIN = (243, 200, 165)
SKIN_D = (214, 160, 125)
HAIR = (62, 38, 30)
SCRUB = (36, 140, 130)
SCRUB_D = (24, 104, 96)
WHITE = (255, 255, 255)
INK = (30, 30, 36)
RED = (214, 58, 48)
GREY = (120, 126, 140)

# arm angles in degrees (0 = right, 90 = down, screen coordinates) for the RIGHT arm (viewer's right);
# the left arm is mirrored. (shoulder, elbow-bend, hand)
POSES = {
    "idle":    {"R": (82, 8, "relaxed"), "L": (82, 8, "relaxed"), "brow": 0},
    "point":   {"R": (-35, 0, "point"), "L": (85, 8, "relaxed"), "brow": 0},
    "explain": {"R": (55, -115, "open"), "L": (85, 8, "relaxed"), "brow": 0},
    "wave":    {"R": (-5, -85, "open"), "L": (85, 8, "relaxed"), "brow": 0},
    "stop":    {"R": (20, -95, "palm"), "L": (85, 8, "relaxed"), "brow": -1},
    "think":   {"R": (173, 126, "fist"), "L": (82, 8, "relaxed"), "brow": 1},
    "thumbs":  {"R": (60, -120, "thumb"), "L": (85, 8, "relaxed"), "brow": 0},
    "shocked": {"R": (40, -150, "open"), "L": (40, -150, "open"), "brow": 1},
}


def lerp(a, b, k):
    return a + (b - a) * k


def blend_pose(p1, p2, k):
    """Mixes two poses (for smooth changes). Hand shape switches half way."""
    a, b = POSES[p1], POSES[p2]
    out = {}
    for side in ("R", "L"):
        out[side] = (lerp(a[side][0], b[side][0], k), lerp(a[side][1], b[side][1], k),
                     a[side][2] if k < 0.5 else b[side][2])
    out["brow"] = lerp(a["brow"], b["brow"], k)
    return out


def _arm(shoulder, ang, bend, mirror, wave=0.0):
    """Returns elbow and hand points."""
    if mirror:
        ang, bend = 180 - ang, -bend
    a1 = math.radians(ang)
    elbow = (shoulder[0] + 118 * math.cos(a1), shoulder[1] + 118 * math.sin(a1))
    a2 = math.radians(ang + bend + wave)
    hand = (elbow[0] + 104 * math.cos(a2), elbow[1] + 104 * math.sin(a2))
    return elbow, hand, a2


def _shapes(pose, mouth, blink, t, pose_name):
    """List of (kind, args, colour, width). Drawn in order (back to front)."""
    S = []
    # back hair (bun) and body
    S.append(("ellipse", (114, 96, 286, 236), HAIR, 0))                         # short hair (back)
    S.append(("poly", [(112, 340), (288, 340), (300, 640), (100, 640)], SCRUB, 0))
    S.append(("rect", (178, 270, 222, 350), SKIN_D, 0))                         # neck
    S.append(("poly", [(170, 336), (230, 336), (200, 392)], SKIN, 0))           # V-neck
    S.append(("line", [(168, 336), (200, 396), (232, 336)], SCRUB_D, 8))
    # stethoscope
    S.append(("line", [(176, 338), (158, 380), (156, 432)], GREY, 7))
    S.append(("line", [(224, 338), (242, 380), (246, 446)], GREY, 7))
    S.append(("ellipse", (232, 440, 262, 470), GREY, 0))
    # badge
    S.append(("rect", (130, 418, 180, 450), WHITE, 0))
    S.append(("rect", (151, 424, 159, 444), RED, 0))
    S.append(("rect", (145, 430, 165, 438), RED, 0))
    # head
    S.append(("ellipse", (122, 112, 278, 298), SKIN, 0))
    S.append(("ellipse", (112, 190, 132, 230), SKIN, 0))                         # ears
    S.append(("ellipse", (268, 190, 288, 230), SKIN, 0))
    # short hair on top with a little quiff, and sideburns
    S.append(("chord", ((116, 98, 284, 262), 180, 360), HAIR, 0))
    S.append(("poly", [(150, 118), (196, 76), (238, 88), (262, 122)], HAIR, 0))
    S.append(("rect", (122, 170, 134, 206), HAIR, 0))
    S.append(("rect", (266, 170, 278, 206), HAIR, 0))
    # brows
    b = pose["brow"]
    S.append(("line", [(148, 188 + 4 * b), (182, 183 - 4 * b)], HAIR, 10))
    S.append(("line", [(218, 183 - 4 * b), (252, 188 + 4 * b)], HAIR, 10))
    # eyes
    if blink:
        S.append(("line", [(152, 210), (178, 210)], INK, 6))
        S.append(("line", [(222, 210), (248, 210)], INK, 6))
    else:
        for cx in (165, 235):
            S.append(("ellipse", (cx - 12, 196, cx + 12, 224), INK, 0))
            S.append(("ellipse", (cx - 4, 201, cx + 4, 209), WHITE, 0))
    S.append(("line", [(198, 222), (194, 238), (202, 240)], SKIN_D, 4))         # nose
    if mouth > 0.08:
        # talking mouth: wide for 'ee', round for 'oo', tall for 'ah' (width changes with the syllable)
        h = 6 + 30 * mouth
        hw = 24 - 10 * abs(math.sin(t * 7.3)) * mouth
        y0 = 254 - h * 0.35
        S.append(("ellipse", (200 - hw, y0, 200 + hw, y0 + h), (110, 30, 40), 0))
        if h > 12:
            S.append(("chord", ((200 - hw + 3, y0 + 1, 200 + hw - 3, y0 + h * 0.7), 180, 360), WHITE, 0))
            S.append(("ellipse", (200 - hw * 0.55, y0 + h * 0.58, 200 + hw * 0.55, y0 + h - 2), (225, 105, 115), 0))
    elif pose_name == "stop":
        S.append(("line", [(184, 262), (216, 262)], (140, 36, 48), 6))
    else:
        S.append(("arc", ((178, 238, 222, 268), 20, 160), (140, 36, 48), 6))
    # arms (drawn last so hands are in front)
    wave = 18 * math.sin(t * 9) if pose_name == "wave" else (6 * math.sin(t * 4) if pose_name == "explain" else 0)
    for side, shoulder, mirror in (("L", (118, 352), True), ("R", (282, 352), False)):
        ang, bend, hand_kind = pose[side]
        elbow, hand, a2 = _arm(shoulder, ang, bend, mirror, wave if side == "R" else 0)
        sleeve = (lerp(shoulder[0], elbow[0], 0.55), lerp(shoulder[1], elbow[1], 0.55))
        S.append(("line", [shoulder, elbow], SKIN, 34))
        S.append(("line", [elbow, hand], SKIN, 31))
        S.append(("line", [shoulder, sleeve], SCRUB, 46))
        S.append(("hand", (hand, a2, hand_kind, mirror), SKIN, 0))
    return S


def _draw(d, shape, grow=0, colour=None):
    kind, args, col, width = shape
    col = colour or col
    if kind == "ellipse":
        x0, y0, x1, y1 = args
        d.ellipse([x0 - grow, y0 - grow, x1 + grow, y1 + grow], fill=col)
    elif kind == "rect":
        x0, y0, x1, y1 = args
        d.rectangle([x0 - grow, y0 - grow, x1 + grow, y1 + grow], fill=col)
    elif kind == "poly":
        d.polygon(args, fill=col, outline=col if grow else None, width=grow * 2 if grow else 0)
    elif kind == "chord":
        (x0, y0, x1, y1), a, b = args
        d.chord([x0 - grow, y0 - grow, x1 + grow, y1 + grow], a, b, fill=col)
    elif kind == "arc":
        box, a, b = args
        d.arc(box, a, b, fill=col, width=width + grow * 2)
    elif kind == "line":
        w = width + grow * 2
        d.line(args, fill=col, width=w, joint="curve")
        for p in (args[0], args[-1]):
            d.ellipse([p[0] - w / 2, p[1] - w / 2, p[0] + w / 2, p[1] + w / 2], fill=col)
    elif kind == "hand":
        (hx, hy), a2, hk, mirror = args
        r = 22 + grow
        d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=col)
        ca, sa = math.cos(a2), math.sin(a2)
        fw = 12 + grow * 2
        if hk == "point":
            d.line([(hx, hy), (hx + 46 * ca, hy + 46 * sa)], fill=col, width=fw)
            d.ellipse([hx + 46 * ca - fw / 2, hy + 46 * sa - fw / 2, hx + 46 * ca + fw / 2, hy + 46 * sa + fw / 2],
                      fill=col)
        elif hk in ("open", "palm"):
            n = 4
            for i in range(n):
                fa = a2 + math.radians(-36 + i * 24)
                L = 34 if hk == "open" else 38
                end = (hx + L * math.cos(fa), hy + L * math.sin(fa))
                d.line([(hx, hy), end], fill=col, width=fw - 1)
                d.ellipse([end[0] - fw / 2, end[1] - fw / 2, end[0] + fw / 2, end[1] + fw / 2], fill=col)
            ta = a2 + math.radians(70 if not mirror else -70)
            end = (hx + 28 * math.cos(ta), hy + 28 * math.sin(ta))
            d.line([(hx, hy), end], fill=col, width=fw)
        elif hk == "thumb":
            end = (hx, hy - 42)
            d.line([(hx, hy), end], fill=col, width=fw + 2)
            d.ellipse([end[0] - (fw + 2) / 2, end[1] - (fw + 2) / 2, end[0] + (fw + 2) / 2, end[1] + (fw + 2) / 2],
                      fill=col)


def draw(pose_name, mouth=0.0, blink=False, t=0.0, pose=None, scale=1.0):
    pose = pose or POSES[pose_name]
    S = 2                                         # drawn at 2x, then scaled down (smooth edges)
    img = Image.new("RGBA", (CW * S, CH * S), (0, 0, 0, 0))
    shapes = _shapes(pose, mouth, blink, t, pose_name)
    bx = lambda b: ((b[0] + OX) * S, b[1] * S, (b[2] + OX) * S, b[3] * S)
    def scaled(shape):
        kind, args, col, width = shape
        if kind in ("ellipse", "rect"):
            args = bx(args)
        elif kind == "poly" or kind == "line":
            args = [((x + OX) * S, y * S) for x, y in args]
        elif kind in ("chord", "arc"):
            box, a, b = args
            args = (bx(box), a, b)
        elif kind == "hand":
            (hx, hy), a2, hk, m = args
            args = (((hx + OX) * S, hy * S), a2, hk, m)
        return (kind, args, col, width * S)
    shapes = [scaled(s) for s in shapes]
    # pass 1: soft shadow, pass 2: white cut-out border, pass 3: colours
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ds = ImageDraw.Draw(shadow)
    for s in shapes:
        _draw(ds, s, grow=10 * S, colour=(60, 40, 30, 70))
    img.alpha_composite(shadow, (7 * S, 10 * S))
    d = ImageDraw.Draw(img)
    for s in shapes:
        _draw(d, s, grow=9 * S, colour=WHITE)
    for s in shapes:
        _draw(d, s)
    out = img.resize((int(CW * scale), int(CH * scale)), Image.LANCZOS)
    return out
