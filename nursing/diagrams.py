"""Diagrams drawn in code for a content scene (shown in place of the icon).

A scene may have "diagram": {"type": ..., "items": [...]}. Item i goes with point i of the scene:
it lights up when the voice reaches that point. Items not reached yet are drawn faintly so the
layout does not jump.

Types:
  ranges  items: {"label", "low", "high", "min"?, "max"?, "unit"?, "text"?}  normal-value bars
  table   items: {"left", "right", "color"?}  rows; "color" is a swatch (hex or a colour name)
  angles  items: {"label", "deg", "text"?, "layer"?}  needles into skin layers
          layer: intradermal | subcutaneous | intramuscular | intravenous (guessed from label)
  body    items: {"part", "value"}  front/back figures; part: head, arms, trunk_front,
          trunk_back, legs, perineum (or a list of these)

draw(spec, k, accent) returns an RGBA image for state k (k = index of the current item, -1 = none).
"""
import math
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = "C:/Windows/Fonts/"
BLACK, BOLD, REG = FONTS + "seguibl.ttf", FONTS + "segoeuib.ttf", FONTS + "segoeui.ttf"
WHITE = (255, 255, 255)
DARK = (11, 11, 20)
DIM = (62, 66, 88)
PANEL = (22, 24, 40)
GREEN = (34, 214, 110)
PALETTE = [(255, 214, 10), (0, 229, 160), (90, 170, 255), (255, 92, 138), (190, 130, 255), (255, 150, 60)]
NAMED = {"yellow": (255, 214, 10), "red": (235, 50, 60), "white": (245, 245, 245), "blue": (40, 120, 255),
         "black": (30, 30, 30), "green": (34, 200, 100), "orange": (255, 140, 30), "purple": (150, 80, 220),
         "pink": (255, 120, 170), "brown": (140, 90, 50), "grey": (150, 150, 150), "gray": (150, 150, 150)}


@lru_cache(None)
def font(path, size):
    return ImageFont.truetype(path, size)


def fit_font(text, path, size, max_w, min_size=22):
    while size > min_size and font(path, size).getlength(text) > max_w:
        size -= 2
    return font(path, size)


def colour(c):
    if isinstance(c, (list, tuple)):
        return tuple(int(v) for v in c[:3])
    c = str(c).strip().lower()
    if c in NAMED:
        return NAMED[c]
    c = c.lstrip("#")
    if len(c) == 6:
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    return (150, 150, 150)


_P = 1.0          # how far the current item has animated in (0..1); set by draw()


def mix(a, b, k):
    return tuple(int(a[i] + (b[i] - a[i]) * k) for i in range(3))


def fade(c, a):
    """Mixes a colour towards the panel colour (a=1 keeps it)."""
    return tuple(int(PANEL[i] + (c[i] - PANEL[i]) * a) for i in range(3))


def num(x):
    if isinstance(x, (int, float)):
        return float(x)
    return float(str(x).replace(",", "").strip())


def fmt(x):
    x = float(x)
    return str(int(x)) if x == int(x) else f"{x:g}"


def finish(img, pad=16):
    """Adds a soft drop shadow so the diagram stands off the background."""
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sh.putalpha(img.getchannel("A").point(lambda v: v * 150 // 255))
    out.alpha_composite(sh, (pad + 4, pad + 8))
    out = out.filter(ImageFilter.GaussianBlur(10))
    out.alpha_composite(img, (pad, pad))
    return out


# ---------------------------------------------------------------- ranges

def draw_ranges(items, k, accent):
    W, rh = 900, 124
    img = Image.new("RGBA", (W, rh * len(items)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, it in enumerate(items):
        y = i * rh
        shown, cur = i <= k, i == k
        a = 1.0 if shown else 0.35
        lo, hi = num(it["low"]), num(it["high"])
        span = hi - lo if hi > lo else max(abs(hi), 1)
        mn = num(it["min"]) if "min" in it else lo - span * 0.8
        mx = num(it["max"]) if "max" in it else hi + span * 0.8
        col = accent if cur else (GREEN if shown else DIM)
        if cur:
            d.rounded_rectangle([0, y + 4, W - 1, y + rh - 4], radius=24, fill=(30, 33, 54, 235),
                                outline=accent + (255,), width=4)
        else:
            d.rounded_rectangle([0, y + 4, W - 1, y + rh - 4], radius=24, fill=(22, 24, 40, 200))
        d.text((28, y + 16), it["label"], font=fit_font(it["label"], BOLD, 38, 430), fill=fade(WHITE, a))
        if shown and (not cur or _P > 0.35):
            val = it.get("text") or f"{fmt(lo)} – {fmt(hi)}{(' ' + it['unit']) if it.get('unit') else ''}"
            d.text((W - 28, y + 16), val, font=fit_font(val, BLACK, 38, 420), fill=col, anchor="ra")
        # track
        tx0, tx1, ty = 28, W - 28, y + 78
        d.rounded_rectangle([tx0, ty - 7, tx1, ty + 7], radius=7, fill=(50, 54, 74))
        fx = lambda v: tx0 + (tx1 - tx0) * max(0.0, min(1.0, (v - mn) / (mx - mn)))
        if shown:
            he = lo + (hi - lo) * (_P if cur else 1.0)
            d.rounded_rectangle([fx(lo), ty - 12, max(fx(he), fx(lo) + 24), ty + 12], radius=12, fill=col)
            for v in (lo, he):
                d.ellipse([fx(v) - 9, ty - 9, fx(v) + 9, ty + 9], fill=WHITE)
        else:
            d.rounded_rectangle([fx(lo), ty - 12, fx(hi), ty + 12], radius=12, fill=(70, 74, 98))
        lowtxt, hightxt = ("LOW", "HIGH")
        f = font(BOLD, 20)
        d.text((tx0, ty + 13), lowtxt, font=f, fill=fade((255, 120, 120), a * 0.8))
        d.text((tx1, ty + 13), hightxt, font=f, fill=fade((255, 120, 120), a * 0.8), anchor="ra")
    return finish(img)


# ---------------------------------------------------------------- table

def draw_table(items, k, accent):
    W, rh, gap = 960, 124, 16
    FS = 52                                  # big enough to read on a phone
    has_sw = any(it.get("color") for it in items)
    lf = font(BLACK, FS)
    left_w = min(440, max(int(lf.getlength(str(it.get("left", "")))) for it in items) + 60)
    if has_sw:
        left_w += 70
    img = Image.new("RGBA", (W, (rh + gap) * len(items) - gap), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, it in enumerate(items):
        y = i * (rh + gap)
        shown, cur = i <= k, i == k
        a = 1.0 if shown else 0.3
        left, right = str(it.get("left", "")), str(it.get("right", ""))
        # left cell
        lfill = accent if cur else (fade((46, 50, 76), 1) if shown else (30, 32, 50))
        d.rounded_rectangle([0, y, left_w, y + rh], radius=22, fill=lfill + (255,))
        x = 26
        if has_sw and it.get("color"):
            sc = colour(it["color"])
            d.ellipse([x, y + rh / 2 - 24, x + 48, y + rh / 2 + 24], fill=fade(sc, a),
                      outline=(255, 255, 255, int(200 * a)), width=3)
            x += 66
        elif has_sw:
            x += 66
        tcol = DARK if cur else fade(WHITE, a)
        d.text((x, y + rh / 2), left, font=fit_font(left, BLACK, FS, left_w - x - 20), fill=tcol, anchor="lm")
        # right cell
        rx = left_w + 12 + (int(140 * (1 - _P) ** 2) if cur else 0)
        d.rounded_rectangle([rx, y, W - 1, y + rh], radius=22,
                            fill=(30, 33, 54, 240) if shown else (22, 24, 40, 200),
                            outline=(accent + (255,)) if cur else None, width=4 if cur else 0)
        if shown:
            f = fit_font(right, BLACK, FS, W - rx - 50, 30)
            d.text((rx + 26, y + rh / 2), right, font=f, fill=accent if cur else WHITE, anchor="lm")
    return finish(img)


# ---------------------------------------------------------------- injection angles

LAYERS = [("Epidermis", 30, (243, 205, 180)), ("Dermis", 70, (232, 160, 140)),
          ("Subcutaneous fat", 130, (246, 222, 140)), ("Muscle", 170, (196, 78, 78))]


def _layer_of(it):
    s = (it.get("layer") or it.get("label", "")).lower()
    for key, name in (("intradermal", "dermis"), ("id", "dermis"), ("subcut", "fat"), ("sc", "fat"),
                      ("intramus", "muscle"), ("im", "muscle"), ("intraven", "vein"), ("iv", "vein")):
        if s.startswith(key) or key in s.split():
            return name
    return "muscle"


def _angle_panel(it, active, cur, accent, S=2):
    """One skin cross-section with one needle. Drawn at S x size."""
    pw, ph = 440, 340
    img = Image.new("RGBA", (pw * S, ph * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, pw * S - 1, ph * S - 1], radius=26 * S, fill=(22, 24, 40, 235),
                        outline=(accent + (255,)) if cur else (255, 255, 255, 40), width=(5 if cur else 2) * S)
    surf = 120
    layers = [("", 14, (243, 205, 180)), ("Dermis", 42, (232, 160, 140)),
              ("Fat", 72, (246, 222, 140)), ("Muscle", 72, (196, 78, 78))]
    y, bounds = surf, {}
    inner = Image.new("RGBA", img.size, (0, 0, 0, 0))
    di = ImageDraw.Draw(inner)
    for name, h, c in layers:
        di.rectangle([0, y * S, pw * S, (y + h) * S], fill=c + (255,))
        bounds[name or "Epi"] = (y, y + h)
        y += h
    m0, m1 = bounds["Muscle"]
    for sx in range(-20, pw, 34):
        di.line([sx * S, (m0 + 10) * S, (sx + 24) * S, (m1 - 8) * S], fill=(168, 58, 58), width=3 * S)
    mask = Image.new("L", img.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, pw * S - 1, ph * S - 1], radius=26 * S, fill=255)
    inner.putalpha(Image.composite(inner.getchannel("A"), Image.new("L", img.size, 0), mask))
    img.alpha_composite(inner)
    d = ImageDraw.Draw(img)
    for name, _, _ in layers:
        if name:
            y0, y1 = bounds[name]
            d.text(((pw - 14) * S, (y0 + y1) / 2 * S), name, font=font(BOLD, 21 * S), fill=(80, 35, 35),
                   anchor="rm")
    layer = _layer_of(it)
    f0, f1 = bounds["Fat"]
    tip_y = {"dermis": bounds["Dermis"][0] + 20, "fat": f1 - 14, "muscle": m0 + 42, "vein": f0 + 26}[layer]
    th = math.radians(max(5.0, min(90.0, num(it["deg"]))))
    inside = (tip_y - surf) / math.sin(th)
    above, barrel = 26, 70
    ext = (inside + above + barrel) * math.cos(th)
    tx = min(pw - 70, 40 + ext) if th < math.radians(80) else pw / 2 - 40
    if layer == "vein":
        d.ellipse([(tx - 30) * S, (tip_y - 14) * S, (tx + 10) * S, (tip_y + 14) * S], fill=(150, 30, 60),
                  outline=(110, 20, 45), width=2 * S)
    ux, uy = -math.cos(th), -math.sin(th)
    if cur and _P < 1:                                  # needle slides in along its own line
        back = inside * (1 - _P) + 30 * (1 - _P)
        tx, tip_y = tx + ux * back, tip_y + uy * back
        inside = max(0.0, inside - back)
    hub = (tx + ux * (inside + above), tip_y + uy * (inside + above))
    end = (hub[0] + ux * barrel, hub[1] + uy * barrel)
    P = lambda q: (q[0] * S, q[1] * S)
    d.line([P((tx, tip_y)), P(hub)], fill=(230, 235, 245), width=4 * S)
    bc = accent if cur else WHITE
    d.line([P(hub), P(end)], fill=bc, width=20 * S)
    d.line([P(hub), P(end)], fill=(255, 255, 255, 120), width=5 * S)
    sx = tx + ux * inside
    r = max(6.0, 44 * (_P if cur else 1))
    d.arc([(sx - r) * S, (surf - r) * S, (sx + r) * S, (surf + r) * S], 180, 180 + math.degrees(th),
          fill=(255, 255, 255), width=3 * S)
    # label in the top-right corner (needles lean to the top-left)
    lab = it.get("text") or f"{fmt(num(it['deg']))}°"
    d.text(((pw - 22) * S, 18 * S), it["label"], font=font(BLACK, 46 * S), fill=accent if cur else WHITE,
           anchor="ra")
    d.text(((pw - 22) * S, 72 * S), lab, font=font(BLACK, 32 * S), fill=WHITE, anchor="ra")
    img = img.resize((pw, ph), Image.LANCZOS)
    if not active:
        img.putalpha(img.getchannel("A").point(lambda v: v * 70 // 255))
    return img


def draw_angles(items, k, accent):
    pw, ph, g = 440, 340, 20
    cols = 1 if len(items) == 1 else 2
    rows = (len(items) + cols - 1) // cols
    img = Image.new("RGBA", (cols * pw + (cols - 1) * g, rows * ph + (rows - 1) * g), (0, 0, 0, 0))
    for i, it in enumerate(items):
        p = _angle_panel(it, i <= k, i == k, accent)
        img.alpha_composite(p, ((i % cols) * (pw + g), (i // cols) * (ph + g)))
    return finish(img)


# ---------------------------------------------------------------- body (rule of nines)

def _figure(cx):
    """Shapes of a simple body figure: part -> list of (kind, box)."""
    return {
        "head": [("ellipse", (cx - 48, 20, cx + 48, 124))],
        "trunk": [("rrect", (cx - 82, 140, cx + 82, 400))],
        "arms": [("rrect", (cx - 134, 146, cx - 92, 410)), ("rrect", (cx + 92, 146, cx + 134, 410))],
        "legs": [("rrect", (cx - 78, 410, cx - 8, 690)), ("rrect", (cx + 8, 410, cx + 78, 690))],
        "perineum": [("rrect", (cx - 22, 392, cx + 22, 440))],
    }


def draw_body(items, k, accent):
    CW, CH = 1000, 780
    img = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    FX, BX = 380, 730
    figs = {"front": _figure(FX), "back": _figure(BX)}
    # which part names light up, and their colour
    lit, labels = {}, []
    for i, it in enumerate(items):
        parts = it["part"] if isinstance(it["part"], list) else [it["part"]]
        shown, cur = i <= k, i == k
        col = mix(DIM, accent, _P) if cur else PALETTE[i % len(PALETTE)]
        for p in parts:
            p = p.lower().replace(" ", "_")
            targets = []
            if p in ("trunk_front", "front_trunk", "chest", "abdomen"):
                targets = [("front", "trunk")]
            elif p in ("trunk_back", "back_trunk", "back"):
                targets = [("back", "trunk")]
            elif p == "perineum":
                targets = [("front", "perineum")]
            elif p in ("head", "arms", "legs", "arm", "leg", "head_neck", "trunk"):
                base = {"arm": "arms", "leg": "legs", "head_neck": "head"}.get(p, p)
                targets = [("front", base), ("back", base)]
            for t in targets:
                if shown:
                    lit[t] = (col, cur)
            if shown and targets:
                labels.append((targets[0], it.get("value", ""), cur, col))
    order = ["trunk", "arms", "legs", "head", "perineum"]
    for side, shapes in figs.items():
        for part in order:
            if part == "perineum" and side == "back":
                continue
            c, cur = lit.get((side, part), (DIM, False))
            for kind, box in shapes[part]:
                fill = c + (255,)
                ol = (255, 255, 255, 255) if cur else (11, 11, 20, 255)
                if kind == "ellipse":
                    d.ellipse(box, fill=fill, outline=ol, width=5 if cur else 3)
                else:
                    d.rounded_rectangle(box, radius=22, fill=fill, outline=ol, width=5 if cur else 3)
        cx = FX if side == "front" else BX
        d.text((cx, 740), side.upper(), font=font(BLACK, 40), fill=WHITE, anchor="mm")
    for (side, part), value, cur, col in labels:
        kind, box = figs[side][part][0]
        cx, cy = (box[0] + box[2]) / 2, (box[1] + box[3]) / 2
        f = font(BLACK, 54 if cur else 44)
        anchor = "mm"
        if part == "arms":
            cx, cy, anchor = box[0] - 14, 300, "rm"
        if part == "legs":
            cx, cy = (figs[side]["legs"][0][1][0] + figs[side]["legs"][1][1][2]) / 2, 600
        if part == "perineum":
            cx, cy, anchor = box[2] + 70, 460, "lm"
            f = font(BLACK, 48 if cur else 40)
        d.text((cx, cy), str(value), font=f, fill=WHITE, anchor=anchor, stroke_width=5, stroke_fill=DARK)
    return finish(img)


DRAW = {"ranges": draw_ranges, "table": draw_table, "angles": draw_angles, "body": draw_body}


def draw(spec, k, accent, p=1.0):
    """p: how far item k has animated in (0..1)."""
    global _P
    _P = max(0.0, min(1.0, p))
    try:
        return DRAW[spec["type"]](spec["items"], k, tuple(accent))
    finally:
        _P = 1.0


def valid(spec):
    """True if the spec can be drawn (used to drop a bad AI-made diagram instead of failing)."""
    try:
        if not isinstance(spec, dict) or spec.get("type") not in DRAW or not 1 <= len(spec["items"]) <= 7:
            return False
        for kk in range(-1, len(spec["items"])):
            draw(spec, kk, PALETTE[1])
        return True
    except Exception:
        return False
