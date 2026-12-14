"""Kinetic-caption Shorts renderer (1080x1920, 30 fps).

Look: dark background with moving colour glows, huge bold captions popping in the centre in time
with the voice, key words flashing colour with a zoom punch and shake, a medical icon badge for each point,
a small fact card for readers, flash-zoom transitions, a quiz with a countdown and an answer reveal.
Every frame is drawn with Pillow and piped straight into ffmpeg.
"""
import math
import os
import re
import subprocess
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from . import audio, voice
from . import anim, diagrams, icons

W, H, FPS = 1080, 1920, 30
FONTS = "C:/Windows/Fonts/"
BLACK, BOLD, EMOJI = FONTS + "seguibl.ttf", FONTS + "segoeuib.ttf", FONTS + "seguiemj.ttf"

WHITE = (255, 255, 255)
DARK = (11, 11, 20)
ACCENTS = [(255, 214, 10), (0, 229, 160), (90, 170, 255), (255, 92, 138)]   # yellow, mint, blue, pink
GREEN, RED = (34, 214, 110), (255, 59, 92)

SAFE_L, SAFE_R = 70, 950           # keep clear of the Shorts buttons on the right
CAP_Y_MAIN, CAP_Y_LOW = 1010, 1395  # caption centre lines

STOP = set("the a an and or of to in on at for is are be with by as it its this that from your you".split())


@lru_cache(None)
def font(path, size):
    return ImageFont.truetype(path, size)


def clamp(x, a=0.0, b=1.0):
    return max(a, min(b, x))


def ease_out_cubic(x):
    x = clamp(x)
    return 1 - (1 - x) ** 3


def ease_out_back(x, s=2.2):
    x = clamp(x)
    return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2


# ---------------------------------------------------------------- drawing helpers

@lru_cache(None)
def emoji_img(ch, size):
    big = 200
    canvas = Image.new("RGBA", (big * 3, big * 3), (0, 0, 0, 0))
    ImageDraw.Draw(canvas).text((big // 2, big // 2), ch, font=font(EMOJI, big), embedded_color=True)
    canvas = canvas.crop(canvas.getbbox())
    s = size / max(canvas.size)
    img = canvas.resize((int(canvas.width * s), int(canvas.height * s)), Image.LANCZOS)
    # soft white glow behind the emoji
    out = Image.new("RGBA", (img.width + 120, img.height + 120), (0, 0, 0, 0))
    ImageDraw.Draw(out).ellipse([40, 40, out.width - 40, out.height - 40], fill=(255, 255, 255, 50))
    out = out.filter(ImageFilter.GaussianBlur(40))
    out.paste(img, (60, 60), img)
    return out


@lru_cache(None)
def icon_img(name, size, accent):
    """A Health Icons medical icon, white on a glowing colour disc."""
    pad = int(size * 0.32)
    full = size + pad * 2
    out = Image.new("RGBA", (full, full), (0, 0, 0, 0))
    # outer glow in the accent colour
    glow = Image.new("RGBA", (full, full), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([pad - 10, pad - 10, pad + size + 10, pad + size + 10], fill=accent + (130,))
    out.alpha_composite(glow.filter(ImageFilter.GaussianBlur(size * 0.12)))
    # disc: accent colour, lighter at the top-left, with a thin bright ring
    k = 4
    big = size * k
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32) / big
    shade = np.clip(1.15 - 0.55 * (0.6 * yy + 0.4 * xx), 0.55, 1.15)[..., None]
    rgb = np.clip(np.array(accent, np.float32) * shade, 0, 255).astype(np.uint8)
    disc = Image.fromarray(np.dstack([rgb, np.full((big, big, 1), 255, np.uint8)]), "RGBA")
    mask = Image.new("L", (big, big), 0)
    ImageDraw.Draw(mask).ellipse([0, 0, big - 1, big - 1], fill=255)
    disc.putalpha(mask)
    ring = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(ring).ellipse([k * 3, k * 3, big - k * 3, big - k * 3], outline=(255, 255, 255, 110), width=k * 5)
    disc.alpha_composite(ring)
    disc = disc.resize((size, size), Image.LANCZOS)
    out.alpha_composite(disc, (pad, pad))
    # white icon with a soft shadow, darkened accent behind it
    ic = Image.open(os.path.join(icons.ICON_DIR, name + ".png")).convert("RGBA")
    s_ = size * 0.58 / max(ic.size)
    ic = ic.resize((max(1, int(ic.width * s_)), max(1, int(ic.height * s_))), Image.LANCZOS)
    sh = Image.new("RGBA", ic.size, tuple(int(c * 0.35) for c in accent) + (0,))
    sh.putalpha(ic.getchannel("A").point(lambda v: v * 160 // 255))
    sh = sh.filter(ImageFilter.GaussianBlur(6))
    x, y = (full - ic.width) // 2, (full - ic.height) // 2
    out.alpha_composite(sh, (x + 5, y + 7))
    out.alpha_composite(ic, (x, y))
    return out


def visual_img(v, size, accent):
    """An icon name from icons.py, or an emoji character (scripts may still set "emoji")."""
    if icons.available(v):
        return icon_img(v, int(size * 0.92), tuple(accent))
    return emoji_img(v, size)


def shadowed(img, offset=8, blur=10, alpha=150):
    """Adds a soft drop shadow under an RGBA image."""
    pad = blur * 2 + offset
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    sh = Image.new("RGBA", img.size, (0, 0, 0, 255))
    sh.putalpha(img.getchannel("A").point(lambda v: v * alpha // 255))
    out.paste(sh, (pad + offset, pad + offset), sh)
    out = out.filter(ImageFilter.GaussianBlur(blur))
    out.paste(img, (pad, pad), img)
    return out


def _segments(text):
    """'**x**' marks highlighted text. Returns words as [[(segment, highlighted)]]."""
    words, hi = [], False
    for raw in text.split():
        segs = []
        for i, part in enumerate(raw.split("**")):
            if i:
                hi = not hi
            if part:
                segs.append((part, hi))
        if segs:
            words.append(segs)
    return words


def rich_text(text, size, max_w, color=WHITE, hi=ACCENTS[0], path=BOLD, align="left", stroke=0,
              spacing=1.2):
    f = font(path, size)
    sp = f.getlength(" ")
    lines, cur, cur_w = [], [], 0
    for segs in _segments(text):
        wl = sum(f.getlength(t) for t, _ in segs)
        if cur and cur_w + sp + wl > max_w:
            lines.append((cur, cur_w))
            cur, cur_w = [], 0
        cur_w += (sp if cur else 0) + wl
        cur.append(segs)
    if cur:
        lines.append((cur, cur_w))
    lh = int(size * spacing)
    width = int(max(lw for _, lw in lines)) + stroke * 2 + 6
    img = Image.new("RGBA", (width, lh * len(lines) + stroke * 2 + int(size * 0.35)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (ws, lw) in enumerate(lines):
        x = stroke + (0 if align == "left" else (width - lw) / 2 - stroke)
        for segs in ws:
            for t, h in segs:
                d.text((x, stroke + i * lh), t, font=f, fill=hi if h else color,
                       stroke_width=stroke, stroke_fill=(0, 0, 0))
                x += f.getlength(t)
            x += sp
    return img


def rounded(w, h, fill, r=28, outline=None, width=0):
    img = Image.new("RGBA", (int(w), int(h)), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle([0, 0, w - 1, h - 1], radius=r, fill=fill,
                                          outline=outline, width=width)
    return img


def fact_card(text, accent):
    inner = rich_text(text, 50, SAFE_R - SAFE_L - 90, hi=accent)
    h = inner.height + 44
    img = rounded(SAFE_R - SAFE_L, h, (20, 22, 36, 215), 30, outline=(255, 255, 255, 40), width=2)
    ImageDraw.Draw(img).rounded_rectangle([18, 20, 28, h - 20], radius=5, fill=accent + (255,))
    img.paste(inner, (52, 18), inner)
    return shadowed(img, 6, 14, 160)


@lru_cache(None)
def chip(text, bg, fg=DARK, size=34):
    f = font(BLACK, size)
    w = int(f.getlength(text)) + 60
    img = rounded(w, int(size * 1.75), bg + (255,), int(size * 0.87))
    ImageDraw.Draw(img).text((w / 2, img.height / 2), text, font=f, fill=fg, anchor="mm")
    return img


def option_button(text, state, accent):
    """state: normal | right | wrong"""
    w, h = SAFE_R - SAFE_L, 112
    if state == "right":
        bg, fg, ol = GREEN + (255,), WHITE, None
    elif state == "wrong":
        bg, fg, ol = (40, 42, 58, 150), (150, 150, 165), None
    else:
        bg, fg, ol = (28, 30, 48, 230), WHITE, accent + (255,)
    img = rounded(w, h, bg, 30, outline=ol, width=4 if ol else 0)
    d = ImageDraw.Draw(img)
    d.text((40, h / 2), text, font=font(BLACK, 50), fill=fg, anchor="lm")
    if state == "right":
        tick = emoji_img("✅", 70)
        img.paste(tick, (w - tick.width - 10, (h - tick.height) // 2), tick)
    return shadowed(img, 6, 12, 140)


def put(frame, img, x, y, alpha=1.0, scale=1.0, anchor="c", rot=0.0):
    if alpha <= 0.01 or scale <= 0.01:
        return
    im = img
    if abs(scale - 1) > 0.005:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if abs(rot) > 0.2:
        im = im.rotate(rot, resample=Image.BILINEAR, expand=True)
    if alpha < 0.995:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v, a=alpha: int(v * a)))
    if anchor == "c":
        x, y = x - im.width / 2, y - im.height / 2
    elif anchor == "ct":
        x = x - im.width / 2
    frame.paste(im, (int(x), int(y)), im)


# ---------------------------------------------------------------- background

class Background:
    """Near-black base with three large soft colour glows drifting around + a faint dot grid."""
    LW, LH = 216, 384

    def __init__(self, seed):
        rng = np.random.default_rng(seed)
        self.blobs = [dict(ph=rng.uniform(0, 6.28), sp=rng.uniform(0.15, 0.3), r=rng.uniform(0.35, 0.5))
                      for _ in range(3)]
        y, x = np.mgrid[0:self.LH, 0:self.LW].astype(np.float32)
        self.x, self.y = x / self.LW, y / self.LH
        vig = np.sqrt((self.x - 0.5) ** 2 + ((self.y - 0.5) * 1.2) ** 2)
        self.vig = np.clip(1.15 - vig * 1.1, 0.35, 1)[..., None]
        grid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(grid)
        for yy in range(30, H, 60):
            for xx in range(30, W, 60):
                d.ellipse([xx - 2, yy - 2, xx + 2, yy + 2], fill=(255, 255, 255, 18))
        self.grid = grid

    def frame(self, t, accent, accent2):
        img = np.zeros((self.LH, self.LW, 3), np.float32) + np.array(DARK, np.float32)
        cols = [accent, accent2, (110, 60, 255)]
        for b, col in zip(self.blobs, cols):
            cx = 0.5 + 0.38 * math.sin(t * b["sp"] + b["ph"])
            cy = 0.5 + 0.40 * math.cos(t * b["sp"] * 0.8 + b["ph"] * 1.3)
            d2 = ((self.x - cx) ** 2 + ((self.y - cy) * 0.56) ** 2) / (b["r"] ** 2 * 0.3)
            img += np.exp(-d2)[..., None] * 0.28 * np.array(col, np.float32)
        img *= self.vig
        out = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
        out.paste(self.grid, (0, 0), self.grid)
        return out


# ---------------------------------------------------------------- timeline

COUNTDOWN = 2.0      # seconds of quiz countdown


def short_outro(text):
    """Keeps the answer, ends with a short follow line."""
    text = re.sub(r"\s*follow (for|us)[^.!?]*[.!?]?\s*$", "", text or "", flags=re.I).strip()
    return (text + " Follow for more!").strip()


def _norm(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def align(parts, ws):
    """Start time of each narration part inside one continuous recording.

    parts: the texts that were joined and spoken in one go; ws: the recording's [(start, end, word)].
    Matches each part's first word in order; if a word can't be found, it estimates from the letters spoken."""
    heard = [_norm(w) for _, _, w in ws]
    total = sum(len(h) for h in heard) or 1
    letters = [sum(len(h) for h in heard[:i]) for i in range(len(heard))]
    want_total = sum(len(_norm(p)) for p in parts) or 1
    starts, i, done = [], 0, 0
    for p in parts:
        first = next((_norm(w) for w in p.split() if _norm(w)), "")
        j = next((k for k in range(i, min(i + 40, len(heard))) if first and heard[k] == first), None)
        if j is None:                       # estimate: same share of letters as in the text
            goal = done / want_total * total
            j = next((k for k in range(i, len(heard)) if letters[k] >= goal), max(i, len(heard) - 1))
        j = min(j, len(ws) - 1)
        starts.append(ws[j][0])
        i = j + 1
        done += len(_norm(p))
    return starts


def tighten(samples, ws, keep=0.2, longer=0.28):
    """Shortens pauses longer than `longer` seconds to `keep` seconds (a breath, not a stop) and moves
    the word times with them. Returns (samples, words)."""
    sr = audio.SR
    hop = int(0.01 * sr)
    n = len(samples) // hop
    loud = np.array([np.abs(samples[i * hop:(i + 1) * hop]).max() > 0.012 for i in range(n)])
    cuts, i = [], 0                         # (start sample, samples removed)
    while i < n:
        if not loud[i]:
            j = i
            while j < n and not loud[j]:
                j += 1
            if (j - i) * hop > longer * sr and i > 0 and j < n:
                cuts.append(((i * hop) + int(keep * sr / 2), (j - i) * hop - int(keep * sr)))
            i = j
        else:
            i += 1
    out, pos = [], 0
    for at, size in cuts:
        out.append(samples[pos:at])
        pos = at + size
    out.append(samples[pos:])

    def move(x):
        s = x * sr
        return (s - sum(size if s >= at + size else max(0, s - at) for at, size in cuts if s > at)) / sr
    return np.concatenate(out), [(move(a), move(b), w) for a, b, w in ws]


def build_timeline(script, cfg, workdir):
    """Speaks the narration and lays the scenes out on a timeline.

    Everything up to the quiz question is ONE recording, so the voice flows like a person talking
    instead of restarting on every line; the answer after the countdown is a second recording.
    Returns (scenes, voice_clips, words, duration)."""
    t = 0.0
    clips, words = [], []
    n = 0

    def speak(parts):
        """Says all parts in one go from time t; returns each part's start time."""
        nonlocal t, n
        path = os.path.join(workdir, f"v{n:02}.mp3")
        n += 1
        ws = voice.speak(" ".join(p.strip() for p in parts), cfg["voice"], cfg["rate"], path)
        samples = audio.load_mp3(path)
        samples, ws = tighten(samples, ws)
        loud = np.flatnonzero(np.abs(samples) > 0.02)
        if len(loud):                       # cut the long silence the voice leaves at the end
            end = max(int(loud[-1] + 0.15 * audio.SR), int(ws[-1][1] * audio.SR) if ws else 0)
            samples = samples[:min(len(samples), end)]
        start = t
        clips.append((start, samples))
        words.extend((start + a, start + b, w) for a, b, w in ws)
        t += len(samples) / audio.SR
        return [start + x for x in align(parts, ws)]

    # 1. what is said, in order, and which scene / point each line belongs to
    hook = dict(kind="hook", start=0.0, title=script["title"], hook=script.get("hook", ""),
                emoji=script.get("emoji") or icons.pick(script.get("topic", ""), script["title"]))
    parts, marks = [script.get("hook_say") or script.get("hook") or script["title"]], [("hook", hook)]
    content = []
    prev = hook
    for sc in script["scenes"]:
        diag = sc.get("diagram")
        s = dict(kind="content", heading=sc["heading"], points=[],
                 diagram=diag if diag and diagrams.valid(diag) else None,
                 emoji=sc.get("emoji") or icons.pick(sc["heading"], sc.get("say", ""), default=prev["emoji"]))
        if sc.get("say"):
            parts.append(sc["say"])
            marks.append(("scene", s))
        for p in sc["points"]:
            pt = dict(text=p["text"], anim=p.get("anim") or sc.get("anim"),
                      emoji=p.get("emoji") or icons.pick(p["text"], p.get("say", ""), default=s["emoji"]))
            s["points"].append(pt)
            if p.get("say"):
                parts.append(p["say"])
                marks.append(("point", pt, s))
            else:
                marks.append(("point", pt, s, "same"))
        content.append(s)
        prev = s
    quiz = None
    if script.get("quiz"):
        q = script["quiz"]
        quiz = dict(kind="quiz", question=q["question"], options=q.get("options", []))
        parts.append(re.sub(r"^\s*(quick quiz|quiz time|quiz)\s*[!:.,]\s*", "", q.get("say") or q["question"],
                            flags=re.I))
        marks.append(("quiz", quiz))

    # 2. speak it in one go and put each scene where its first line starts
    spoken = [m for m in marks if not (m[0] == "point" and len(m) == 4)]
    times = speak(parts)
    at = dict(zip(map(id, spoken), times))
    last = 0.0
    for m in marks:
        if m[0] == "point":
            pt, s = m[1], m[2]
            pt["at"] = at.get(id(m), last)
            last = pt["at"]
            if "start" not in s:
                s["start"] = pt["at"] - 0.15
        elif m[0] == "scene":
            m[1]["start"] = at[id(m)] - 0.15
            last = at[id(m)]
        elif m[0] == "quiz":
            quiz["start"] = at[id(m)] - 0.15
            quiz["q_at"] = at[id(m)]
    scenes = [hook] + content
    t += 0.1
    if quiz:
        quiz["countdown_at"] = t
        t += COUNTDOWN + 0.2
        scenes.append(quiz)
    outro = script.get("outro", "")
    m = re.match(r"\s*Answer:\s*([A-D])\)", outro)
    s = dict(kind="outro", start=t - 0.1, text=outro, answer="ABCD".index(m.group(1)) if m else None,
             options=script.get("quiz", {}).get("options", []))
    speak([short_outro(script.get("outro_say", ""))])
    t += 0.45
    scenes.append(s)
    for i, sc in enumerate(scenes):
        sc["end"] = scenes[i + 1]["start"] if i + 1 < len(scenes) else t
    return scenes, clips, words, t


# ---------------------------------------------------------------- painter

class Painter:
    def __init__(self, script, cfg, scenes, words, duration):
        self.cfg, self.scenes, self.duration = cfg, scenes, duration
        self.bg = Background(sum(map(ord, script["id"])))
        self.topic = script.get("topic", "Nursing").upper()
        self.brand = cfg["channel"]
        # key words = highlighted words in the script (skip single letters and filler words)
        keys = set()
        for sc in script["scenes"]:
            for p in sc["points"]:
                for segs in _segments(p["text"]):
                    for txt, h in segs:
                        w = re.sub(r"[^a-z0-9]", "", txt.lower())
                        if h and (len(w) >= 3 or w.isdigit()) and w not in STOP:
                            keys.add(w)
        self.words = [(a, b, w, re.sub(r"[^a-z0-9]", "", w.lower()) in keys) for a, b, w in words]
        self.groups = self._group(self.words)
        self.key_times = [a for a, b, w, k in self.words if k]
        for i, s in enumerate(scenes):
            s["accent"] = ACCENTS[i % len(ACCENTS)]
            s["accent2"] = ACCENTS[(i + 1) % len(ACCENTS)]
            self._prepare(s)
        self._cap = {}

    @staticmethod
    def _group(words):
        groups, g = [], []
        for j, w in enumerate(words):
            g.append(w)
            nxt = words[j + 1] if j + 1 < len(words) else None
            if (len(g) == 3 or (len(g) == 2 and len(w[2]) > 9) or w[2][-1:] in ".,?!:;"
                    or (nxt and nxt[0] - w[1] > 0.2) or w[3]):
                groups.append(g)
                g = []
        if g:
            groups.append(g)
        return groups

    def _prepare(self, s):
        acc = s["accent"]
        s["img_chip"] = chip(self.topic, acc)
        k = s["kind"]
        if k == "hook":
            s["img_badge"] = chip(self.cfg["badge"], WHITE, DARK, 34)
            s["img_title"] = shadowed(rich_text(s["title"].upper(), 96, 900, path=BLACK, align="center",
                                                stroke=5, spacing=1.08))
            s["img_emoji"] = visual_img(s["emoji"], 340, acc)
        elif k == "content":
            s["img_head"] = shadowed(rich_text(s["heading"].upper(), 74, SAFE_R - SAFE_L, path=BLACK,
                                               stroke=4, spacing=1.05))
            s["img_emoji_head"] = visual_img(s["emoji"], 340, acc)
            if s.get("diagram"):
                top = 205 + s["img_head"].height + 6
                box_w, box_h = SAFE_R - SAFE_L + 60, 1170 - top
                states = []
                for kk in range(-1, len(s["diagram"]["items"])):
                    im = diagrams.draw(s["diagram"], kk, acc)
                    sc = min(box_w / im.width, box_h / im.height, 1.0)
                    if sc < 1:
                        im = im.resize((int(im.width * sc), int(im.height * sc)), Image.LANCZOS)
                    states.append(im)
                s["img_diag"] = states
                s["diag_y"] = top + box_h / 2
                s["diag_box"] = (box_w, box_h)
            s["anim_top"] = 205 + s["img_head"].height + 10
            for i, p in enumerate(s["points"]):
                spec = p.get("anim") or (None if s.get("diagram") else anim.AUTO.get(p["emoji"]))
                p["anim_spec"] = spec if spec and anim.valid(spec) else None
                p["img_card"] = fact_card(p["text"], acc)
                p["img_emoji"] = visual_img(p["emoji"], 300, acc)
                p["img_count"] = chip(f"{i + 1}/{len(s['points'])}", WHITE, DARK, 28)
        elif k == "quiz":
            s["img_badge"] = chip("QUICK QUIZ", ACCENTS[0], DARK, 44)
            s["img_q"] = shadowed(rich_text(s["question"], 64, 900, path=BLACK, align="center", stroke=4))
            s["img_opts"] = [option_button(o, "normal", acc) for o in s["options"]]
            s["img_cta"] = rich_text("Comment your answer!", 50, 900, color=ACCENTS[0], path=BLACK,
                                     align="center", stroke=3)
        else:
            s["img_opts"] = [option_button(o, "right" if i == s["answer"] else "wrong", acc)
                             for i, o in enumerate(s["options"])]
            s["img_follow"] = chip("  FOLLOW  ", RED, WHITE, 60)
            s["img_ch"] = rich_text(self.brand, 52, 900, color=WHITE, path=BLACK, align="center", stroke=3)
            s["img_sub"] = rich_text("New nursing topic every day", 42, 900, color=(200, 205, 220),
                                     align="center")

    # -- icon with its own motion (heart beats, lungs breathe, germs wobble...)
    def _icon(self, f, img, icon, x, y, t, lt, appear, accent):
        if appear <= 0.01:
            return
        kind = anim.behaviour(icon)
        sc, rot, dx, dy = anim.motion(kind, t, lt)
        R = img.width * 0.30 * appear
        fx, x0, y0 = anim.extras(kind, t, x + dx, y + dy, R, accent)
        if appear < 0.999:
            fx.putalpha(fx.getchannel("A").point(lambda v, a=min(1.0, appear): int(v * a)))
        f.paste(fx, (x0, y0), fx)
        put(f, img, x + dx, y + dy, 1, appear * sc, rot=rot)

    # -- kinetic captions
    def _caption_img(self, gi, act):
        key = (gi, act)
        if key in self._cap:
            return self._cap[key]
        g = self.groups[gi]
        parts = [re.sub(r"[.,?!:;]+$", "", w).upper() for _, _, w, _ in g]
        size = 128
        while True:
            f = font(BLACK, size)
            sp = f.getlength(" ")
            widths = [f.getlength(p) for p in parts]
            lines, cur, cw = [], [], 0
            for i, wd in enumerate(widths):
                if cur and cw + sp + wd > 900:
                    lines.append(cur)
                    cur, cw = [], 0
                cw += (sp if cur else 0) + wd
                cur.append(i)
            lines.append(cur)
            maxw = max(sum(widths[i] for i in ln) + sp * (len(ln) - 1) for ln in lines)
            orphan = len(lines) == 2 and len(lines[-1]) == 1 and len(parts[lines[-1][0]]) <= 4
            if (len(lines) <= 2 and maxw <= 900 and not orphan) or size <= 70:
                break
            size -= 8
        lh = int(size * 1.08)
        img = Image.new("RGBA", (960, lh * len(lines) + 40), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        for li, ln in enumerate(lines):
            lw = sum(widths[i] for i in ln) + sp * (len(ln) - 1)
            x = (960 - lw) / 2
            for i in ln:
                col = ACCENTS[1] if g[i][3] else ACCENTS[0] if i == act else WHITE
                d.text((x, 10 + li * lh), parts[i], font=f, fill=col, stroke_width=10, stroke_fill=(0, 0, 0))
                x += widths[i] + sp
        img = shadowed(img, 10, 12, 170)
        self._cap[key] = img
        return img

    def _caption(self, t):
        for gi, g in enumerate(self.groups):
            if g[0][0] - 0.04 <= t <= g[-1][1] + 0.12:
                act = 0
                for i, w in enumerate(g):
                    if t >= w[0]:
                        act = i
                since = t - g[0][0]
                pop = ease_out_back(since / 0.16) if since < 0.16 else 1.0
                return self._caption_img(gi, act), 0.55 + 0.45 * pop
        return None, 1

    # -- camera effects
    def _camera(self, t, scene):
        z, dx, dy = 1.0, 0.0, 0.0
        since_scene = t - scene["start"]
        if since_scene < 0.35:
            z += 0.10 * (1 - ease_out_cubic(since_scene / 0.35))
        for kt in self.key_times:
            d = t - kt
            if 0 <= d < 0.3:
                z += 0.05 * (1 - ease_out_cubic(d / 0.3))
                if d < 0.16:
                    amp = 9 * (1 - d / 0.16)
                    dx += amp * math.sin(d * 90)
                    dy += amp * math.cos(d * 70)
                break
        z += 0.012 * (1 + math.sin(t * 0.7))        # slow breathing zoom
        return z, dx, dy

    def draw(self, t):
        scene = self.scenes[0]
        for s in self.scenes:
            if s["start"] <= t:
                scene = s
        f = self.bg.frame(t, scene["accent"], scene["accent2"])
        self._scene(f, scene, t)
        cap, sc = self._caption(t)
        if cap is not None:
            y = {"hook": 1240, "content": CAP_Y_MAIN}.get(scene["kind"], CAP_Y_LOW)
            if scene.get("img_diag"):
                y = CAP_Y_LOW + 10
            put(f, cap, W / 2, y, 1, sc)
        z, dx, dy = self._camera(t, scene)
        if z > 1.003 or abs(dx) + abs(dy) > 0.5:
            cw, ch = W / z, H / z
            x0, y0 = (W - cw) / 2 + dx, (H - ch) / 2 + dy
            f = f.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
        fl = t - scene["start"]
        if scene is not self.scenes[0] and 0 <= fl < 0.14:          # flash on scene change
            f = Image.blend(f, Image.new("RGB", (W, H), WHITE), 0.32 * (1 - fl / 0.14))
        # fixed HUD: progress bar + channel handle (not moved by the camera)
        d = ImageDraw.Draw(f)
        d.rounded_rectangle([SAFE_L, 52, SAFE_R, 62], radius=5, fill=(60, 62, 78))
        d.rounded_rectangle([SAFE_L, 52, SAFE_L + (SAFE_R - SAFE_L) * clamp(t / self.duration), 62],
                            radius=5, fill=scene["accent"])
        d.text((SAFE_L, 80), self.brand, font=font(BOLD, 32), fill=(210, 215, 230))
        return f

    def _scene(self, f, s, t):
        lt = t - s["start"]
        k = s["kind"]
        if k == "hook":
            # everything is on screen from the very first frame (that frame is what people scroll past),
            # with a quick zoom-in punch
            punch = 1 + 0.08 * (1 - ease_out_cubic(lt / 0.3))
            put(f, s["img_badge"], W / 2, 250, 1, punch)
            self._icon(f, s["img_emoji"], s["emoji"], W / 2, 500, t, lt, punch, s["accent"])
            put(f, s["img_title"], W / 2, 720, 1, punch, anchor="ct")
        elif k == "content":
            put(f, s["img_chip"], SAFE_L, 150, 1, anchor="lt")
            sl = ease_out_cubic(lt / 0.35)
            put(f, s["img_head"], SAFE_L - 24 + (1 - sl) * 120, 205, sl, anchor="lt")
            pts = [p for p in s["points"] if t >= p["at"] - 0.05]
            cur = pts[-1] if pts else None
            bob = 10 * math.sin(t * 2.6)
            if s.get("img_diag"):
                n = len(s["img_diag"]) - 1
                k = min(len(pts), n)                        # index into states (0 = nothing lit)
                ent = ease_out_back((lt - 0.1) / 0.45)
                if k >= 1 and len(pts) <= n and cur is not None and t - cur["at"] < 0.5:
                    pr = ease_out_cubic((t - cur["at"]) / 0.5)
                    im = diagrams.draw(s["diagram"], k - 1, s["accent"], pr)
                    bw, bh = s["diag_box"]
                    sc = min(bw / im.width, bh / im.height, 1.0)
                    if sc < 1:
                        im = im.resize((int(im.width * sc), int(im.height * sc)), Image.BILINEAR)
                    put(f, im, W / 2, s["diag_y"], 1, ent)
                else:
                    put(f, s["img_diag"][k], W / 2, s["diag_y"], 1, ent)
                if cur is not None:                         # the diagram shows the fact: no card
                    put(f, cur["img_count"], SAFE_R - cur["img_count"].width, 150, 1, anchor="lt")
            elif cur is None:
                self._icon(f, s["img_emoji_head"], s["emoji"], W / 2, 640, t, lt,
                           ease_out_back((lt - 0.1) / 0.45), s["accent"])
            else:
                pl = t - cur["at"]
                if cur["anim_spec"]:
                    im = anim.full_frame(cur["anim_spec"], t, pl, s["accent"])
                    top = s["anim_top"]
                    sc = min((SAFE_R - SAFE_L + 40) / im.width, (840 - top) / im.height, 1.0)
                    if sc < 1:
                        im = im.resize((int(im.width * sc), int(im.height * sc)), Image.BILINEAR)
                    put(f, im, W / 2, top + (840 - top) / 2, 1, ease_out_back(pl / 0.4))
                else:
                    self._icon(f, cur["img_emoji"], cur["emoji"], W / 2, 640, t, pl, ease_out_back(pl / 0.4),
                               s["accent"])
                cs = ease_out_cubic(pl / 0.3)
                put(f, cur["img_card"], W / 2, 1180 + (1 - cs) * 80, cs, anchor="ct")
                put(f, cur["img_count"], SAFE_R - cur["img_count"].width, 150, 1, anchor="lt")
        elif k == "quiz":
            put(f, s["img_badge"], W / 2, 230, 1, ease_out_back(lt / 0.45) * (1 + 0.04 * math.sin(t * 8)))
            put(f, s["img_q"], W / 2, 320, 1, ease_out_back((lt - 0.1) / 0.45), anchor="ct")
            y = 340 + s["img_q"].height + 20
            for i, o in enumerate(s["img_opts"]):
                oa = ease_out_cubic((t - s["q_at"] - 0.5 - i * 0.3) / 0.3)
                put(f, o, W / 2 + (1 - oa) * 300, y, oa, anchor="ct")
                y += o.height - 6
            c = t - s["countdown_at"]
            if c >= 0:
                cx, cy, r = W / 2, y + 125, 90
                d = ImageDraw.Draw(f)
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(20, 22, 36), outline=(255, 255, 255), width=8)
                d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * clamp(c / COUNTDOWN), fill=ACCENTS[0], width=14)
                cs_ = c / (COUNTDOWN / 3)
                n = max(1, 3 - int(cs_))
                fs = int(110 * (1 + 0.25 * (1 - ease_out_cubic((cs_ - int(cs_)) / 0.25))))
                d.text((cx, cy), str(n), font=font(BLACK, fs), fill=WHITE, anchor="mm")
                put(f, s["img_cta"], W / 2, cy + r + 30, clamp(c / 0.3), anchor="ct")
        else:
            y = 300
            for i, o in enumerate(s["img_opts"]):
                sc = 1.0
                if i == s["answer"]:
                    sc = ease_out_back(lt / 0.45) * (1 + 0.02 * math.sin(t * 6))
                put(f, o, W / 2, y + o.height / 2, 1, sc)
                y += o.height - 6
            put(f, s["img_ch"], W / 2, 850, 1, ease_out_back((lt - 0.4) / 0.4), anchor="ct")
            put(f, s["img_sub"], W / 2, 930, ease_out_cubic((lt - 0.5) / 0.4), anchor="ct")
            put(f, s["img_follow"], W / 2, 1110, 1, ease_out_back((lt - 0.6) / 0.5) * (1 + 0.06 * math.sin(t * 7)))


# ---------------------------------------------------------------- main entry

def render(script, cfg, out_path, workdir):
    os.makedirs(workdir, exist_ok=True)
    scenes, clips, words, duration = build_timeline(script, cfg, workdir)
    if cfg.get("theme") == "paper":
        from .paper_render import PaperPainter
        painter = PaperPainter(script, cfg, scenes, words, duration)
    else:
        painter = Painter(script, cfg, scenes, words, duration)
    sfx = {
        "whoosh": [s["start"] for s in scenes[1:]],
        "pop": [p["at"] for s in scenes if s["kind"] == "content" for p in s["points"]],
        # clock ticking twice a second through the quiz countdown
        "tick": [s["countdown_at"] + i * 0.5 for s in scenes if s["kind"] == "quiz"
                 for i in range(int(COUNTDOWN / 0.5))],
        "ding": [s["start"] + 0.1 for s in scenes if s["kind"] == "outro"],
    }
    wav = os.path.join(workdir, "mix.wav")
    audio.mix(duration, clips, sfx, wav, music_dir=cfg.get("music_dir"), seed=script["id"])
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", wav,
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
           "-shortest", "-movflags", "+faststart", os.path.abspath(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(duration * FPS)):
        proc.stdin.write(painter.draw(i / FPS).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    return duration
