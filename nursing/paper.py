"""Paper-cutout collage theme: cream paper with torn edges, cut-out stickers with a white border and
shadow, text on white paper strips, coloured tape labels and red doodle marks. All drawn in code."""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
PAPER = (240, 234, 222)
INK = (30, 30, 36)
RED = (214, 58, 48)
GREEN = (46, 160, 90)
ACCENTS = [(214, 58, 48), (30, 128, 116), (222, 146, 24), (58, 94, 176)]
FONTS = "C:/Windows/Fonts/"
BLACK, BOLD = FONTS + "seguibl.ttf", FONTS + "segoeuib.ttf"


@lru_cache(None)
def font(path, size):
    return ImageFont.truetype(path, size)


def _torn(rng, n, base, amp):
    """A jagged edge: list of offsets."""
    x, out = base, []
    for _ in range(n):
        x += rng.uniform(-amp, amp)
        x = base + (x - base) * 0.85
        out.append(x)
    return out


def background(seed):
    rng = np.random.default_rng(seed)
    # paper grain: fine noise + soft blotches
    fine = rng.normal(0, 1, (H // 2, W // 2)).astype(np.float32)
    blot = Image.fromarray(((rng.normal(0, 1, (H // 32, W // 32)) * 40 + 128).clip(0, 255)).astype(np.uint8))
    blot = np.asarray(blot.resize((W // 2, H // 2), Image.BICUBIC), np.float32) - 128
    lum = fine * 4.0 + blot * 0.10
    base = np.array(PAPER, np.float32)[None, None, :] + lum[..., None]
    img = Image.fromarray(base.clip(0, 255).astype(np.uint8)).resize((W, H), Image.BILINEAR)
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(140):                                         # paper fibres
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        a, L = rng.uniform(0, math.pi), rng.uniform(8, 30)
        c = (120, 110, 95, int(rng.uniform(10, 30)))
        d.line([x, y, x + L * math.cos(a), y + L * math.sin(a)], fill=c, width=1)
    # torn grey paper down both sides, with a shadow on the inside edge
    sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sh)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dl = ImageDraw.Draw(layer)
    step = 14
    for side in (0, 1):
        edge = _torn(rng, H // step + 2, 34, 9)
        pts = [(e if side == 0 else W - e, i * step) for i, e in enumerate(edge)]
        poly = ([(0 if side == 0 else W, 0)] + pts + [(0 if side == 0 else W, H)])
        ds.polygon([(x + (8 if side == 0 else -8), y + 6) for x, y in poly], fill=(0, 0, 0, 70))
        dl.polygon(poly, fill=(200, 196, 188, 255))
        # torn white fibre line on the edge
        dl.line(pts, fill=(250, 248, 242, 255), width=4)
    img = img.convert("RGBA")
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(8)))
    img.alpha_composite(layer)
    return img.convert("RGB")


def shadow_under(img, off=(6, 10), blur=9, alpha=95):
    pad = blur * 2 + max(abs(off[0]), abs(off[1]))
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    s = Image.new("RGBA", img.size, (40, 30, 20, 0))
    s.putalpha(img.getchannel("A").point(lambda v: v * alpha // 255))
    out.alpha_composite(s, (pad + off[0], pad + off[1]))
    out = out.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(img, (pad, pad))
    return out


def sticker(img, border=14, rot=0.0):
    """Cut-out look: thick white border around the shape, soft shadow, slight tilt."""
    pad = border + 4
    base = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    base.alpha_composite(img, (pad, pad))
    a = base.getchannel("A")
    small = a.resize((a.width // 2, a.height // 2), Image.BILINEAR)
    grown = small.filter(ImageFilter.MaxFilter(border // 2 * 2 + 1)).resize(a.size, Image.BILINEAR)
    grown = grown.filter(ImageFilter.GaussianBlur(1.2)).point(lambda v: 255 if v > 90 else 0)
    white = Image.new("RGBA", base.size, (255, 255, 255, 0))
    white.putalpha(grown)
    white.alpha_composite(base)
    if rot:
        white = white.rotate(rot, resample=Image.BICUBIC, expand=True)
    return shadow_under(white)


def colour_icon(path, size, colour):
    ic = Image.open(path).convert("RGBA")
    s = size / max(ic.size)
    ic = ic.resize((max(1, int(ic.width * s)), max(1, int(ic.height * s))), Image.LANCZOS)
    out = Image.new("RGBA", ic.size, tuple(colour) + (0,))
    out.putalpha(ic.getchannel("A"))
    return out


def strip(content, pad=(26, 12), rot=0.0, fill=(255, 255, 255)):
    """Puts content (RGBA) on a white paper strip with slightly rough ends."""
    w, h = content.width + pad[0] * 2, content.height + pad[1] * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(w * 7 + h)
    left = [(rng.uniform(0, 5), y) for y in range(0, h + 1, 6)]
    right = [(w - rng.uniform(0, 5), y) for y in range(h, -1, -6)]
    d.polygon(left + right, fill=tuple(fill) + (255,))
    img.alpha_composite(content, (pad[0], pad[1]))
    if rot:
        img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
    return shadow_under(img, (4, 6), 6, 70)


@lru_cache(None)
def tape(text, bg=RED, fg=(255, 255, 255), size=34, rot=-2.0):
    """A coloured tape label with zig-zag torn ends."""
    f = font(BLACK, size)
    w, h = int(f.getlength(text)) + 64, int(size * 1.7)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    zz = 7
    left = [(0 if i % 2 else zz, y) for i, y in enumerate(range(0, h + 1, h // 6 or 1))]
    right = [(w - (0 if i % 2 else zz), y) for i, y in enumerate(range(h, -1, -(h // 6 or 1)))]
    d.polygon(left + right, fill=tuple(bg) + (255,))
    d.text((w / 2, h / 2), text, font=f, fill=fg, anchor="mm")
    if rot:
        img = img.rotate(rot, resample=Image.BICUBIC, expand=True)
    return shadow_under(img, (3, 5), 5, 70)


def text_img(text, size, max_w, colour=INK, hi=RED, path=BLACK, align="left", spacing=1.1):
    """Like render.rich_text, in ink colours ('**x**' = highlighted)."""
    from .render import _segments
    f = font(path, size)
    sp = f.getlength(" ")
    lines, cur, cw = [], [], 0
    for segs in _segments(text):
        wl = sum(f.getlength(t) for t, _ in segs)
        if cur and cw + sp + wl > max_w:
            lines.append((cur, cw))
            cur, cw = [], 0
        cw += (sp if cur else 0) + wl
        cur.append(segs)
    if cur:
        lines.append((cur, cw))
    lh = int(size * spacing)
    width = int(max(lw for _, lw in lines)) + 6
    img = Image.new("RGBA", (width, lh * len(lines) + int(size * 0.3)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i, (ws, lw) in enumerate(lines):
        x = 0 if align == "left" else (width - lw) / 2
        for segs in ws:
            for t, h in segs:
                d.text((x, i * lh), t, font=f, fill=hi if h else colour)
                x += f.getlength(t)
            x += sp
    return img


@lru_cache(None)
def _card_frame(w, h, pad, tape_on):
    """White photo-card with shadow (and a strip of tape on top), cached by size."""
    cw, ch = w + pad * 2, h + pad * 2
    card = Image.new("RGBA", (cw, ch), (255, 255, 255, 255))
    out = shadow_under(card, (6, 10), 10, 90)
    if tape_on:
        tw, th = int(min(220, cw * 0.35)), 46
        t = Image.new("RGBA", (tw, th), (235, 225, 190, 200))
        t = t.rotate(-4, resample=Image.BICUBIC, expand=True)
        out.alpha_composite(t, ((out.width - t.width) // 2, 4))
    return out


def card(img, pad=16, tape_on=True):
    fr = _card_frame(img.width, img.height, pad, tape_on).copy()
    off = (fr.width - img.width) // 2
    top = off - 4                                  # shadow padding is symmetric; nudge up for the offset
    fr.alpha_composite(img, (off - 3, top - 1))
    return fr


def doodles(img_size, since, colour=RED, n=7, seed=0):
    """Hand-drawn 'surprise' lines around a sticker, growing in over 0.25 s. Returns RGBA overlay."""
    s = img_size
    out = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(out)
    k = max(0.0, min(1.0, since / 0.25))
    if k <= 0:
        return out
    rng = np.random.default_rng(seed)
    c = s / 2
    for i in range(n):
        a = -math.pi * 0.95 + i * (math.pi * 0.9 / (n - 1)) + rng.uniform(-0.08, 0.08)
        r0 = s * 0.36
        L = s * rng.uniform(0.07, 0.11) * k
        x0, y0 = c + r0 * math.cos(a), c + r0 * math.sin(a)
        d.line([x0, y0, x0 + L * math.cos(a), y0 + L * math.sin(a)], fill=tuple(colour) + (255,), width=9)
    return out
