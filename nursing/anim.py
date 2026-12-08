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


FULL = {"ecg": ecg, "iv": iv, "cpr": cpr}
AUTO = {"cardiogram": {"type": "ecg"}, "ecg-heart": {"type": "ecg"}, "cpr": {"type": "cpr"},
        "iv-drip": {"type": "iv"}}


def full_frame(spec, t, lt, accent):
    kw = {k: v for k, v in spec.items() if k != "type"}
    return FULL[spec["type"]](t, lt, tuple(accent), **kw)


def valid(spec):
    try:
        full_frame(spec, 1.0, 1.0, (0, 229, 160))
        return True
    except Exception:
        return False
