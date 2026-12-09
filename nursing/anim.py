"""Animations drawn in code.

1. Icon motion: every icon badge moves in a way that fits it (a heart beats and sends out pulse
   rings, lungs breathe, germs wobble, drops drip, warnings shake, babies rock...).
2. Full animations for key topics, chosen by a point's/scene's "anim" field or by its icon:
     {"type": "ecg", "variant": "normal|high_k|low_k|brady|tachy", "hr": 72, "label": "..."}
     {"type": "iv", "text": "10 mEq/hr", "bag": "KCl"}
     {"type": "cpr", "rate": 110, "depth": "5-6 cm"}
Everything returns RGBA images; render.py places them.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

FONTS = "C:/Windows/Fonts/"
BLACK, BOLD = FONTS + "seguibl.ttf", FONTS + "segoeuib.ttf"
WHITE = (255, 255, 255)
DARK = (11, 11, 20)
_fonts = {}


def font(path, size):
    k = (path, size)
    if k not in _fonts:
        _fonts[k] = ImageFont.truetype(path, size)
    return _fonts[k]


def g(x, mu, sd):
    return math.exp(-((x - mu) / sd) ** 2)


# ---------------------------------------------------------------- 1. icon motion

BEHAVIOUR = {
    "heart": "beat", "ecg-heart": "beat", "cardiogram": "beat", "defibrillator": "beat", "cpr": "beat",
    "bp": "beat", "oximeter": "beat",
    "lungs": "breathe", "pneumonia": "breathe", "tb": "breathe", "cough": "breathe", "oxygen": "breathe",
    "ventilator": "breathe",
    "virus": "wobble", "bacteria": "wobble", "mosquito": "wobble", "microscope": "wobble",
    "alert": "shake", "poison": "shake", "burn": "shake",
    "blood": "drip", "iv-bag": "drip", "iv-drip": "drip", "transfusion": "drip", "wash-hands": "drip",
    "glucometer": "drip", "kidneys": "drip",
    "brain": "spark", "exam": "spark", "eye": "spark",
    "baby": "rock", "child": "rock", "mother": "rock", "breastfeeding": "rock", "pregnant": "rock",
    "fetus": "rock", "elderly": "rock",
    "pills": "bounce", "pharmacy": "bounce", "nutrition": "bounce", "test-tubes": "bounce",
    "syringe": "push", "vaccine": "push",
    "thermometer": "glow", "vomiting": "shake",
}


def behaviour(icon):
    return BEHAVIOUR.get(icon, "float")


def beat_pulse(t, bpm=72):
    ph = (t * bpm / 60) % 1
    return g(ph, 0.04, 0.05) + 0.55 * g(ph, 0.24, 0.05), ph


def motion(kind, t, lt):
    """(scale, rotation, dx, dy) for the icon badge."""
    s, rot, dx, dy = 1.0, 0.0, 0.0, 10 * math.sin(t * 2.6)
    if kind == "beat":
        p, _ = beat_pulse(t)
        s, dy = 1 + 0.11 * p, 0
    elif kind == "breathe":
        s, dy = 1 + 0.07 * math.sin(t * 2 * math.pi / 3.2), 0
    elif kind == "wobble":
        rot, s = 9 * math.sin(t * 3.1), 1 + 0.035 * math.sin(t * 5.3)
    elif kind == "shake":
        ph = t % 1.6
        if ph < 0.45:
            dx = 14 * math.sin(ph * 55) * (1 - ph / 0.45)
            rot = 4 * math.sin(ph * 47) * (1 - ph / 0.45)
    elif kind == "rock":
        rot, dy = 7 * math.sin(t * 1.7), 6 * math.sin(t * 3.4)
    elif kind == "bounce":
        b = abs(math.sin(t * math.pi * 1.1))
        dy, s = -34 * b, 1 + 0.04 * (1 - b)
    elif kind == "push":
        ph = (t * 0.8) % 1
        k = math.sin(ph * math.pi) ** 2
        dx, dy, rot = 22 * k, 22 * k, 0
    elif kind == "spark":
        s = 1 + 0.03 * math.sin(t * 4)
    return s, rot, dx, dy


def extras(kind, t, cx, cy, R, accent):
    """Effects around the badge, drawn on a full-frame overlay region. Returns (image, x0, y0)."""
    pad = int(R * 2.1)
    size = pad * 2
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = pad
    acc = tuple(accent)
    if kind == "beat":
        # a ring leaves the heart on every beat
        _, ph = beat_pulse(t)
        for k in range(2):
            age = (ph + k) / (72 / 60) if k else ph / (72 / 60)
            r = R * (1.0 + 0.9 * age / 1.6)
            a = int(200 * max(0.0, 1 - age / 1.4))
            if a > 0:
                d.ellipse([c - r, c - r, c + r, c + r], outline=acc + (a,), width=6)
    elif kind == "breathe":
        # air particles drifting up while breathing in
        for i in range(10):
            ph = (t * 0.35 + i / 10) % 1
            ang = i * 2.39
            r = R * (1.75 - 0.75 * ph)
            x, y = c + r * math.cos(ang), c + r * math.sin(ang) * 0.9
            a = int(180 * math.sin(ph * math.pi))
            d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=(255, 255, 255, a))
    elif kind == "wobble":
        for i in range(6):
            ang = t * (0.6 + 0.1 * i) + i * 1.05
            r = R * (1.35 + 0.15 * math.sin(t * 2 + i))
            x, y = c + r * math.cos(ang), c + r * math.sin(ang)
            rr = 9 + 4 * (i % 3)
            d.ellipse([x - rr, y - rr, x + rr, y + rr], fill=acc + (150,), outline=(255, 255, 255, 160), width=2)
            for sp in range(6):                     # little spikes like a virus
                a2 = sp * math.pi / 3 + t
                d.line([x + rr * math.cos(a2), y + rr * math.sin(a2),
                        x + (rr + 6) * math.cos(a2), y + (rr + 6) * math.sin(a2)], fill=acc + (150,), width=2)
    elif kind == "shake":
        ph = t % 1.6
        a = int(220 * max(0.0, 1 - ph / 0.6))
        r = R * (1.05 + 0.5 * ph / 0.6)
        if a > 0:
            d.ellipse([c - r, c - r, c + r, c + r], outline=(255, 70, 90, a), width=8)
    elif kind == "drip":
        for k in range(3):
            ph = (t * 0.9 + k / 3) % 1
            x = c + (k - 1) * R * 0.35
            y = c + R * 0.95 + ph * R * 0.9
            a = int(230 * (1 - ph))
            w, h = 12, 18
            d.ellipse([x - w, y - w, x + w, y + w], fill=acc + (a,))
            d.polygon([(x - w * 0.85, y - 4), (x + w * 0.85, y - 4), (x, y - h - 8)], fill=acc + (a,))
    elif kind == "spark":
        for i in range(8):
            slot = int(t * 3 + i * 0.37)
            rng = np.random.default_rng(slot * 31 + i)
            ang, rad = rng.uniform(0, 6.28), R * rng.uniform(1.15, 1.6)
            ph = (t * 3 + i * 0.37) % 1
            x, y = c + rad * math.cos(ang), c + rad * math.sin(ang)
            a = int(255 * math.sin(ph * math.pi))
            L = 10 + 8 * math.sin(ph * math.pi)
            d.line([x - L, y, x + L, y], fill=(255, 255, 255, a), width=4)
            d.line([x, y - L, x, y + L], fill=(255, 255, 255, a), width=4)
    elif kind == "rock":
        for i in range(4):                          # soft rising hearts
            ph = (t * 0.4 + i / 4) % 1
            x = c + (i - 1.5) * R * 0.55 + 10 * math.sin(t * 2 + i)
            y = c - R * 0.9 - ph * R * 0.8
            a = int(200 * math.sin(ph * math.pi))
            s = 11
            d.ellipse([x - s * 2, y - s, x, y + s], fill=(255, 110, 150, a))
            d.ellipse([x, y - s, x + s * 2, y + s], fill=(255, 110, 150, a))
            d.polygon([(x - s * 2 + 1, y + 2), (x + s * 2 - 1, y + 2), (x, y + s * 2.4)], fill=(255, 110, 150, a))
    elif kind in ("bounce", "push"):
        # shadow under the icon
        b = abs(math.sin(t * math.pi * 1.1)) if kind == "bounce" else 0.3
        w = R * (0.8 - 0.25 * b)
        y = c + R * 1.15
        d.ellipse([c - w, y - 12, c + w, y + 12], fill=(0, 0, 0, int(110 - 50 * b)))
    elif kind == "glow":
        a = int(120 + 100 * math.sin(t * 3))
        r = R * 1.15
        d.ellipse([c - r, c - r, c + r, c + r], outline=(255, 120, 60, a), width=10)
    else:                                           # float: three orbiting sparkles
        for i in range(3):
            ang = t * 1.2 + i * 2.09
            x, y = c + R * 1.3 * math.cos(ang), c + R * 1.3 * math.sin(ang) * 0.6
            d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(255, 255, 255, 170))
    return img, int(cx - pad), int(cy - pad)


# ---------------------------------------------------------------- 2. full animations

def _ss(w, h, S=2):
    return Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))


def ecg_value(ph, variant):
    p_amp, t_amp, t_sd, u = 0.12, 0.30, 0.05, 0.0
    if variant == "high_k":
        p_amp, t_amp, t_sd = 0.04, 0.95, 0.028
    elif variant == "low_k":
        t_amp, u = 0.07, 0.2
    v = (p_amp * g(ph, 0.14, 0.03) - 0.12 * g(ph, 0.265, 0.008) + 1.0 * g(ph, 0.29, 0.011)
         - 0.28 * g(ph, 0.315, 0.01) + t_amp * g(ph, 0.52, t_sd) + u * g(ph, 0.70, 0.035))
    return v


def ecg(t, lt, accent, variant="normal", hr=None, label=None):
    hr = hr or {"brady": 48, "tachy": 130}.get(variant, 72)
    label = label if label is not None else {"high_k": "High K+  :  tall peaked T", "low_k": "Low K+  :  flat T, U wave",
                                             "brady": "Bradycardia", "tachy": "Tachycardia"}.get(variant, "Normal sinus rhythm")
    S, w, h = 2, 880, 470
    img = _ss(w, h, S)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=34 * S, fill=(8, 16, 14, 245),
                        outline=(90, 110, 100, 255), width=4 * S)
    sx0, sy0, sx1, sy1 = 30, 80, w - 30, h - 70                   # screen
    for gx in range(sx0, sx1, 38):
        d.line([gx * S, sy0 * S, gx * S, sy1 * S], fill=(20, 60, 40), width=S)
    for gy in range(sy0, sy1, 38):
        d.line([sx0 * S, gy * S, sx1 * S, gy * S], fill=(20, 60, 40), width=S)
    green = (60, 255, 140)
    win = 3.0                                                     # seconds across the screen
    sw = sx1 - sx0
    sweep = (lt % win) / win * sw
    cyc = math.floor(lt / win) * win
    mid, amp = (sy0 + sy1) / 2 + 40, (sy1 - sy0) * 0.62
    pts_a, pts_b = [], []
    for xp in range(0, int(sw), 2):
        if sweep < xp < sweep + 26:
            continue
        tau = (cyc if xp <= sweep else cyc - win) + xp / sw * win
        if tau < 0:
            continue
        v = ecg_value((tau * hr / 60) % 1, variant)
        pt = ((sx0 + xp) * S, (mid - v * amp) * S)
        (pts_a if xp <= sweep else pts_b).append(pt)
    for pts in (pts_b, pts_a):
        if len(pts) > 1:
            d.line(pts, fill=(30, 120, 70), width=11 * S, joint="curve")
            d.line(pts, fill=green, width=5 * S, joint="curve")
    if pts_a:
        x, y = pts_a[-1]
        d.ellipse([x - 9 * S, y - 9 * S, x + 9 * S, y + 9 * S], fill=WHITE)
    # header: HR with a blinking heart
    p, _ = beat_pulse(lt, hr)
    d.text((30 * S, 20 * S), "ECG  II", font=font(BOLD, 34 * S), fill=(140, 200, 170))
    d.text(((w - 30) * S, 12 * S), f"{hr}", font=font(BLACK, 56 * S), fill=green, anchor="ra")
    hx = (w - 30) * S - font(BLACK, 56 * S).getlength(f"{hr}") - 50 * S
    r = (14 + 6 * p) * S
    d.ellipse([hx - r, 44 * S - r, hx + r, 44 * S + r], fill=(255, 80, 100))
    d.text((30 * S, (h - 52) * S), label, font=font(BLACK, 38 * S), fill=accent)
    return img.resize((w, h), Image.LANCZOS)


def iv(t, lt, accent, text="IV infusion", bag="NS"):
    S, w, h = 2, 640, 820
    img = _ss(w, h, S)
    d = ImageDraw.Draw(img)
    P = lambda *v: [x * S for x in v]
    d.line(P(320, 0, 320, 40), fill=(160, 165, 180), width=8 * S)              # hook
    # bag
    bx0, by0, bx1, by1 = 205, 40, 435, 330
    d.rounded_rectangle(P(bx0, by0, bx1, by1), radius=40 * S, fill=(230, 240, 255, 70),
                        outline=(220, 230, 255), width=5 * S)
    level = by0 + 70 + 40 * ((lt * 0.03) % 1)
    d.rounded_rectangle(P(bx0 + 10, level, bx1 - 10, by1 - 10), radius=30 * S, fill=tuple(accent) + (200,))
    d.text(P(320, 150), bag, font=font(BLACK, 54 * S), fill=WHITE, anchor="mm", stroke_width=3 * S,
           stroke_fill=DARK)
    # drip chamber
    d.rectangle(P(305, by1, 335, by1 + 30), fill=(200, 205, 215))
    cx0, cy0, cx1, cy1 = 280, by1 + 30, 360, by1 + 170
    d.rounded_rectangle(P(cx0, cy0, cx1, cy1), radius=22 * S, fill=(230, 240, 255, 60),
                        outline=(220, 230, 255), width=4 * S)
    d.rounded_rectangle(P(cx0 + 6, cy1 - 45, cx1 - 6, cy1 - 6), radius=14 * S, fill=tuple(accent) + (220,))
    ph = (lt * 1.1) % 1
    dy = cy0 + 10 + ph ** 2 * 90
    if ph < 0.9:
        d.ellipse(P(320 - 10, dy - 10, 320 + 10, dy + 10), fill=tuple(accent))
        d.polygon([(310 * S, dy * S - 3 * S), (330 * S, dy * S - 3 * S), (320 * S, dy * S - 24 * S)], fill=tuple(accent))
    # tubing down to the pump
    d.line(P(320, cy1, 320, cy1 + 60, 250, cy1 + 120, 250, 560), fill=(225, 230, 240), width=10 * S, joint="curve")
    # pump
    d.rounded_rectangle(P(70, 560, 570, 790), radius=30 * S, fill=(40, 44, 66), outline=(120, 125, 150), width=4 * S)
    d.rounded_rectangle(P(100, 590, 540, 700), radius=16 * S, fill=(10, 30, 24))
    d.text(P(320, 645), text, font=font(BLACK, 54 * S), fill=(60, 255, 140), anchor="mm")
    on = (lt * 2) % 1 < 0.5
    d.ellipse(P(110, 725, 140, 755), fill=(60, 255, 140) if on else (20, 80, 50))
    d.text(P(160, 740), "INFUSING", font=font(BOLD, 30 * S), fill=(170, 175, 195), anchor="lm")
    # moving dots inside the tube
    for k in range(4):
        q = (lt * 0.8 + k / 4) % 1
        y = cy1 + 120 + q * (560 - cy1 - 120)
        d.ellipse(P(250 - 6, y - 6, 250 + 6, y + 6), fill=tuple(accent))
    return img.resize((w, h), Image.LANCZOS)


def cpr(t, lt, accent, rate=110, depth="5–6 cm"):
    S, w, h = 2, 860, 640
    img = _ss(w, h, S)
    d = ImageDraw.Draw(img)
    P = lambda *v: [x * S for x in v]
    ph = (lt * rate / 60) % 1
    push = math.sin(ph * math.pi) ** 2 if ph < 0.5 else 0.0      # down half the time, then full recoil
    comp = 46 * push
    # patient chest (side view: a rounded mound on a bed)
    d.rounded_rectangle(P(40, 520, 820, 560), radius=14 * S, fill=(70, 75, 100))
    top = 330 + comp
    d.chord(P(140, top, 720, 522 + (522 - top)), 180, 360, fill=(240, 190, 160), outline=(200, 150, 125),
            width=4 * S)
    # arms and stacked hands
    hy = top - 10
    d.line(P(430, hy - 40, 360, 40), fill=(100, 150, 230), width=46 * S)
    d.line(P(430, hy - 40, 500, 40), fill=(90, 140, 220), width=46 * S)
    d.rounded_rectangle(P(370, hy - 60, 490, hy + 5), radius=30 * S, fill=(245, 200, 170), outline=(200, 150, 125),
                        width=3 * S)
    # depth arrow
    ax = 770
    d.line(P(ax, 330, ax, 376), fill=tuple(accent), width=8 * S)
    d.polygon([(ax * S - 18 * S, 370 * S), (ax * S + 18 * S, 370 * S), (ax * S, 392 * S)], fill=tuple(accent))
    d.text(P(ax - 20, 300), depth, font=font(BLACK, 42 * S), fill=WHITE, anchor="rs")
    # counter and rate
    n = int(lt * rate / 60) % 30 + 1
    d.text(P(60, 40), f"{n}", font=font(BLACK, 120 * S), fill=tuple(accent), anchor="lt")
    d.text(P(62, 175), "of 30", font=font(BOLD, 36 * S), fill=(200, 205, 220), anchor="lt")
    d.text(P(800, 50), f"{rate}/min", font=font(BLACK, 52 * S), fill=WHITE, anchor="ra")
    return img.resize((w, h), Image.LANCZOS)


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _icon_png(name):
    import os
    path = os.path.join(os.path.dirname(__file__), "icons", name + ".png")
    k = ("png", name)
    if k not in _fonts:
        _fonts[k] = Image.open(path).convert("RGBA")
    return _fonts[k]


def lungs(t, lt, accent, rate=16, label=None):
    """Lungs that breathe in and out, with air flowing in through the trachea."""
    S, w, h = 1, 760, 640                          # the lungs are a picture, so no supersampling needed
    img = _ss(w, h, S)
    d = ImageDraw.Draw(img)
    period = 60.0 / rate
    ph = (lt % period) / period
    breath = math.sin(ph * math.pi) ** 2 if ph < 0.5 else math.sin(ph * math.pi) ** 2 * 0.98
    base = _icon_png("lungs")
    sz = int(430 * S * (1 + 0.10 * breath))
    sy = int(430 * S * (1 + 0.06 * breath))
    lung = base.resize((sz, sy), Image.BILINEAR)
    tint = Image.new("RGBA", lung.size, (255, 130, 150, 255))
    tint.putalpha(lung.getchannel("A"))
    cx, cy = w * S // 2, int(330 * S)
    q = 4                                          # glow drawn small, blurred, then scaled up (fast)
    glow = Image.new("RGBA", (img.width // q, img.height // q), (0, 0, 0, 0))
    small = lung.resize((lung.width // q, lung.height // q), Image.BILINEAR)
    gl = Image.new("RGBA", small.size, tuple(accent) + (0,))
    gl.putalpha(small.getchannel("A").point(lambda v: int(v * (0.35 + 0.4 * breath))))
    glow.alpha_composite(gl, ((cx - lung.width // 2) // q, (cy - lung.height // 2) // q))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)).resize(img.size, Image.BILINEAR))
    img.alpha_composite(tint, (cx - lung.width // 2, cy - lung.height // 2))
    # air particles: down the trachea when breathing in, up when breathing out
    for k in range(7):
        q = (k / 7 + lt * 0.9) % 1
        if ph < 0.5:
            y = (40 + q * 120) * S
        else:
            y = (160 - q * 120) * S
        a = int(220 * math.sin(q * math.pi))
        x = cx + int(10 * S * math.sin(k * 2.1 + lt * 3))
        r = 8 * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 255, 255, a))
    word = "Breathe in" if ph < 0.5 else "Breathe out"
    d.text((40 * S, 30 * S), word, font=font(BLACK, 44 * S), fill=tuple(accent))
    n = int(lt / period) + 1
    d.text(((w - 40) * S, 30 * S), f"{rate}/min", font=font(BLACK, 44 * S), fill=WHITE, anchor="ra")
    if label:
        d.text((w * S // 2, (h - 40) * S), label, font=font(BLACK, 40 * S), fill=WHITE, anchor="mm",
               stroke_width=4 * S, stroke_fill=DARK)
    return img.resize((w, h), Image.LANCZOS)


def _status_colour(v, lo, hi):
    if v < lo:
        return (90, 170, 255)
    if v > hi:
        return (255, 80, 90)
    return (60, 230, 130)


def thermometer(t, lt, accent, value=37.0, unit="°C", lo=34, hi=42, normal=(36.5, 37.5), label=None):
    """Liquid rises to the value; the normal band is marked on the scale."""
    S, w, h = 2, 720, 760
    img = _ss(w, h, S)
    d = ImageDraw.Draw(img)
    P = lambda *v: [x * S for x in v]
    x0, x1, top, bot = 300, 360, 60, 560                          # tube
    d.rounded_rectangle(P(x0 - 14, top - 14, x1 + 14, bot + 20), radius=44 * S, fill=(235, 240, 250, 60),
                        outline=(225, 230, 245), width=5 * S)
    d.ellipse(P(330 - 80, bot - 30, 330 + 80, bot + 130), fill=(235, 240, 250, 60), outline=(225, 230, 245),
              width=5 * S)
    yv = lambda v: bot - (bot - top) * (v - lo) / (hi - lo)
    if normal:
        d.rectangle(P(x1 + 22, yv(normal[1]), x1 + 50, yv(normal[0])), fill=(60, 230, 130, 200))
        d.text(P(x1 + 60, (yv(normal[0]) + yv(normal[1])) / 2), "normal", font=font(BOLD, 26 * S),
               fill=(60, 230, 130), anchor="lm")
    span = hi - lo
    step = 1 if span <= 12 else 5 if span <= 60 else 10
    v = lo + step - (lo % step) if lo % step else lo
    while v <= hi:
        y = yv(v)
        d.line(P(x0 - 40, y, x0 - 18, y), fill=(200, 205, 220), width=3 * S)
        d.text(P(x0 - 50, y), f"{v:g}", font=font(BOLD, 28 * S), fill=(200, 205, 220), anchor="rm")
        v += step
    cur = lo + (value - lo) * _ease(lt / 1.4)
    col = _status_colour(cur, normal[0] if normal else lo, normal[1] if normal else hi)
    d.ellipse(P(330 - 62, bot - 12, 330 + 62, bot + 112), fill=col)
    d.rounded_rectangle(P(x0 + 6, yv(cur), x1 - 6, bot + 20), radius=24 * S, fill=col)
    d.text(P(610, 300), f"{cur:.1f}" if abs(value - round(value)) > 1e-6 or span <= 12 else f"{cur:.0f}",
           font=font(BLACK, 76 * S), fill=col, anchor="mm")
    d.text(P(610, 370), unit, font=font(BLACK, 44 * S), fill=WHITE, anchor="mm")
    if label:
        d.text(P(w / 2, h - 40), label, font=font(BLACK, 40 * S), fill=WHITE, anchor="mm", stroke_width=4 * S,
               stroke_fill=DARK)
    return img.resize((w, h), Image.LANCZOS)


def gauge(t, lt, accent, value=120, lo=0, hi=200, text=None, unit="mmHg",
          zones=((0, 90, "blue"), (90, 120, "green"), (120, 140, "yellow"), (140, 200, "red")), label=None):
    """Dial with coloured zones; the needle swings to the value."""
    S, w, h = 2, 820, 620
    img = _ss(w, h, S)
    d = ImageDraw.Draw(img)
    cx, cy, R = 410 * S, 430 * S, 330 * S
    named = {"blue": (90, 170, 255), "green": (60, 230, 130), "yellow": (255, 214, 10), "red": (255, 80, 90),
             "orange": (255, 150, 60)}
    ang = lambda v: 180 + 180 * (max(lo, min(hi, v)) - lo) / (hi - lo)
    for a, b, c in zones:
        col = named.get(c, (150, 150, 150)) if isinstance(c, str) else tuple(c)
        d.arc([cx - R, cy - R, cx + R, cy + R], ang(a), ang(b), fill=col, width=46 * S)
    for k in range(11):
        v = lo + (hi - lo) * k / 10
        a = math.radians(ang(v))
        r1, r2 = R - 40 * S, R - 70 * S
        d.line([cx + r1 * math.cos(a), cy + r1 * math.sin(a), cx + r2 * math.cos(a), cy + r2 * math.sin(a)],
               fill=(220, 225, 235), width=4 * S)
        if k % 2 == 0:
            r3 = R - 105 * S
            d.text((cx + r3 * math.cos(a), cy + r3 * math.sin(a)), f"{v:g}", font=font(BOLD, 28 * S),
                   fill=(200, 205, 220), anchor="mm")
    # needle with a little overshoot
    x = lt / 1.3
    k = 1 + 0.08 * math.sin(x * 9) * math.exp(-x * 3) if x < 1.6 else 1
    cur = lo + (value - lo) * min(1.0, _ease(x)) * k
    a = math.radians(ang(cur))
    L = R - 60 * S
    d.line([cx, cy, cx + L * math.cos(a), cy + L * math.sin(a)], fill=WHITE, width=12 * S)
    d.ellipse([cx - 28 * S, cy - 28 * S, cx + 28 * S, cy + 28 * S], fill=WHITE)
    shown = text if (text and x >= 1) else f"{cur:.0f}"
    d.text((cx, cy + 90 * S), f"{shown} {unit}", font=font(BLACK, 64 * S), fill=tuple(accent), anchor="mm")
    if label:
        d.text((cx, 40 * S), label, font=font(BLACK, 44 * S), fill=WHITE, anchor="mm")
    return img.resize((w, h), Image.LANCZOS)


def glucometer(t, lt, accent, value=100, unit="mg/dL", low=70, high=180, label=None):
    """A meter that counts up to the reading and shows LOW / NORMAL / HIGH."""
    S, w, h = 2, 620, 820
    img = _ss(w, h, S)
    d = ImageDraw.Draw(img)
    oy = 40 if label else 0
    P = lambda *v: [x * S + (oy * S if i % 2 else 0) for i, x in enumerate(v)]
    d.rounded_rectangle(P(110, 40, 510, 640), radius=70 * S, fill=(52, 58, 86), outline=(130, 140, 170),
                        width=5 * S)
    d.rounded_rectangle(P(150, 100, 470, 380), radius=30 * S, fill=(14, 30, 24))
    cur = value * _ease(lt / 1.2)
    col = _status_colour(cur, low, high) if lt > 1.2 else (60, 255, 140)
    d.text(P(310, 220), f"{cur:.0f}", font=font(BLACK, 120 * S), fill=col, anchor="mm")
    d.text(P(310, 320), unit, font=font(BOLD, 36 * S), fill=(150, 200, 170), anchor="mm")
    if lt > 1.2:
        st = "LOW" if value < low else "HIGH" if value > high else "NORMAL"
        blink = (lt * 2) % 1 < 0.7
        if blink:
            d.rounded_rectangle(P(200, 420, 420, 490), radius=20 * S, fill=_status_colour(value, low, high))
            d.text(P(310, 455), st, font=font(BLACK, 44 * S), fill=DARK, anchor="mm")
    d.ellipse(P(270, 530, 350, 610), fill=(80, 88, 120))
    # test strip with a drop of blood
    d.rectangle(P(285, 640, 335, 760), fill=(235, 235, 240))
    d.ellipse(P(292, 700, 328, 736), fill=(200, 30, 50))
    if label:
        d.text((w / 2 * S, 28 * S), label, font=font(BLACK, 38 * S), fill=WHITE, anchor="mm", stroke_width=4 * S,
               stroke_fill=DARK)
    return img.resize((w, h), Image.LANCZOS)


def oximeter(t, lt, accent, spo2=98, hr=80, label=None):
    """Finger pulse oximeter: SpO2 counts up, pulse wave scrolls."""
    S, w, h = 2, 820, 560
    img = _ss(w, h, S)
    d = ImageDraw.Draw(img)
    P = lambda *v: [x * S for x in v]
    d.rounded_rectangle(P(40, 60, 780, 500), radius=60 * S, fill=(52, 58, 86), outline=(130, 140, 170),
                        width=5 * S)
    d.rounded_rectangle(P(80, 100, 740, 400), radius=26 * S, fill=(8, 14, 22))
    cur = 80 + (spo2 - 80) * _ease(lt / 1.2)
    col = (60, 230, 130) if cur >= 95 else (255, 214, 10) if cur >= 90 else (255, 80, 90)
    d.text(P(110, 120), "SpO2 %", font=font(BOLD, 30 * S), fill=(150, 190, 210))
    d.text(P(110, 160), f"{cur:.0f}", font=font(BLACK, 130 * S), fill=col)
    d.text(P(470, 120), "PR bpm", font=font(BOLD, 30 * S), fill=(150, 190, 210))
    d.text(P(470, 160), f"{hr}", font=font(BLACK, 96 * S), fill=(255, 214, 10))
    # pleth wave
    pts = []
    for xp in range(0, 300, 3):
        tau = lt - (300 - xp) / 300 * 2.0
        ph = (tau * hr / 60) % 1
        v = g(ph, 0.18, 0.07) + 0.35 * g(ph, 0.42, 0.06)
        pts.append(((440 + xp) * S, (380 - 70 * v) * S))
    d.line(pts, fill=(90, 200, 255), width=5 * S, joint="curve")
    p_, _ = beat_pulse(lt, hr)
    d.rounded_rectangle(P(700, 370 - 120 * p_, 725, 370), radius=6 * S, fill=(90, 200, 255))
    # finger in the clip
    d.rounded_rectangle(P(240, 430, 580, 520), radius=40 * S, fill=(240, 190, 160), outline=(200, 150, 125),
                        width=4 * S)
    if label:
        d.text(P(w / 2, 30), label, font=font(BLACK, 38 * S), fill=WHITE, anchor="mm", stroke_width=4 * S,
               stroke_fill=DARK)
    return img.resize((w, h), Image.LANCZOS)


FULL = {"ecg": ecg, "iv": iv, "cpr": cpr, "lungs": lungs, "thermometer": thermometer,
        "gauge": gauge, "glucometer": glucometer, "oximeter": oximeter}
# No automatic animations: their default numbers (HR 72, 16 breaths/min...) can contradict the point
# (e.g. "normal" breathing shown for DKA). Animations appear only when a script asks for them with real values.
AUTO = {}


def full_frame(spec, t, lt, accent):
    kw = {k: v for k, v in spec.items() if k != "type"}
    return FULL[spec["type"]](t, lt, tuple(accent), **kw)


def valid(spec):
    try:
        full_frame(spec, 1.0, 1.0, (0, 229, 160))
        return True
    except Exception:
        return False
