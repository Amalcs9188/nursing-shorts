"""Makes the channel logo (800x800) and banner (2560x1440) in the same style as the videos."""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from nursing.render import BLACK, BOLD, DARK, ACCENTS, WHITE, emoji_img, font, shadowed  # noqa: E402

OUT = os.path.dirname(os.path.abspath(__file__))
YELLOW, MINT, BLUE, PINK = ACCENTS


def glow_bg(w, h, spots):
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    img = np.zeros((h, w, 3), np.float32) + np.array(DARK, np.float32)
    for cx, cy, r, col, k in spots:
        d2 = ((x - cx * w) ** 2 + (y - cy * h) ** 2) / (r * min(w, h)) ** 2
        img += np.exp(-d2)[..., None] * k * np.array(col, np.float32)
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).convert("RGBA")


def ecg(draw, x0, y, width, amp, color, w=10):
    pts, seg = [], width / 6
    for i in range(7):
        bx = x0 + i * seg
        if i in (2, 4):
            pts += [(bx - seg * 0.35, y), (bx - seg * 0.2, y - amp), (bx, y + amp * 0.6), (bx + seg * 0.15, y)]
        else:
            pts.append((bx, y))
    draw.line(pts, fill=color, width=w, joint="curve")


def logo():
    s = 800
    img = glow_bg(s, s, [(0.3, 0.25, 0.55, MINT, 0.35), (0.8, 0.85, 0.5, BLUE, 0.35), (0.5, 0.5, 0.3, YELLOW, 0.08)])
    d = ImageDraw.Draw(img)
    # pulse line behind the number
    lay = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    ecg(ImageDraw.Draw(lay), 60, 470, 680, 110, MINT + (255,), 16)
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(10)))
    img.alpha_composite(lay)
    steth = emoji_img("🩺", 190)
    img.alpha_composite(steth, ((s - steth.width) // 2, 70))
    txt = Image.new("RGBA", (s, 330), (0, 0, 0, 0))
    td = ImageDraw.Draw(txt)
    f = font(BLACK, 270)
    w60, ws = f.getlength("60"), f.getlength("s")
    x = (s - w60 - ws) / 2
    td.text((x, 0), "60", font=f, fill=WHITE, stroke_width=12, stroke_fill=(0, 0, 0))
    td.text((x + w60, 0), "s", font=f, fill=YELLOW, stroke_width=12, stroke_fill=(0, 0, 0))
    txt = shadowed(txt, 10, 14, 180)
    img.alpha_composite(txt, ((s - txt.width) // 2, 300 - (txt.height - 330) // 2))
    d = ImageDraw.Draw(img)
    d.text((s / 2, 690), "NURSING", font=font(BLACK, 76), fill=WHITE, anchor="mm",
           stroke_width=5, stroke_fill=(0, 0, 0))
    img.convert("RGB").save(os.path.join(OUT, "logo_800.png"))
    # circle preview (how YouTube shows it)
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).ellipse([0, 0, s, s], fill=255)
    prev = Image.new("RGBA", (s, s), (255, 255, 255, 0))
    prev.paste(img, (0, 0), m)
    prev.save(os.path.join(OUT, "logo_circle_preview.png"))


def banner():
    w, h = 2560, 1440
    img = glow_bg(w, h, [(0.25, 0.45, 0.35, MINT, 0.3), (0.75, 0.55, 0.35, BLUE, 0.3), (0.5, 0.5, 0.2, PINK, 0.12)])
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ecg(ImageDraw.Draw(lay), 0, 880, w, 70, MINT + (120,), 8)
    img.alpha_composite(lay.filter(ImageFilter.GaussianBlur(6)))
    img.alpha_composite(lay)
    d = ImageDraw.Draw(img)
    # everything important inside the 1546x423 safe area (visible on every device)
    cx, cy = w / 2, h / 2
    title = Image.new("RGBA", (1500, 200), (0, 0, 0, 0))
    td = ImageDraw.Draw(title)
    f = font(BLACK, 150)
    parts = [("NURSING IN ", WHITE), ("60", WHITE), ("s", YELLOW)]
    total = sum(f.getlength(p) for p, _ in parts)
    x = (1500 - total) / 2
    for p, c in parts:
        td.text((x, 0), p, font=f, fill=c, stroke_width=8, stroke_fill=(0, 0, 0))
        x += f.getlength(p)
    title = shadowed(title, 10, 14, 180)
    img.alpha_composite(title, (int(cx - title.width / 2), int(cy - 175 - (title.height - 200) / 2)))
    steth = emoji_img("🩺", 150)
    img.alpha_composite(steth, (int(cx - 820 - steth.width / 2), int(cy - 110 - steth.height / 2)))
    baby = emoji_img("🫀", 150)
    img.alpha_composite(baby, (int(cx + 820 - baby.width / 2), int(cy - 110 - baby.height / 2)))
    d.text((cx, cy + 50), "Nursing exam topics explained in under 60 seconds", font=font(BOLD, 56),
           fill=(225, 230, 245), anchor="mm")
    tags = [("BSc Nursing", MINT), ("GNM", YELLOW), ("NCLEX", BLUE), ("Daily quiz", PINK)]
    f2 = font(BLACK, 44)
    widths = [f2.getlength(t) + 70 for t, _ in tags]
    x = cx - (sum(widths) + 30 * (len(tags) - 1)) / 2
    for (t, c), wd in zip(tags, widths):
        d.rounded_rectangle([x, cy + 120, x + wd, cy + 195], radius=38, fill=c)
        d.text((x + wd / 2, cy + 157), t, font=f2, fill=DARK, anchor="mm")
        x += wd + 30
    d.text((cx, cy + 255), "NEW SHORT EVERY DAY  •  6 PM", font=font(BLACK, 40), fill=YELLOW, anchor="mm")
    img.convert("RGB").save(os.path.join(OUT, "banner_2560x1440.png"), optimize=True)


if __name__ == "__main__":
    logo()
    banner()
    print("saved to", OUT)
