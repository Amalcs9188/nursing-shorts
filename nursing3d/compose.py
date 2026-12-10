"""Step 3 of the 3D video: put titles, tables/diagrams, quiz, captions and sound over the Blender frames.

  python -m nursing3d.compose build3d/shock output/nursing3d/shock.mp4
"""
import json
import math
import os
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402
from nursing import diagrams, render as R  # noqa: E402
from nursing.render import (ACCENTS, BLACK, BOLD, COUNTDOWN, DARK, FPS, H, SAFE_L, SAFE_R, W, WHITE,  # noqa: E402
                            chip, clamp, ease_out_back, ease_out_cubic, font, put, rich_text, shadowed)

CAP_Y = 1590          # caption centre line (above the Shorts title/buttons area)
PANEL_TOP = 150


def glass(base, box, radius=44, dark=150):
    """Frosted-glass panel: blur what's behind, darken it, thin light border."""
    x0, y0, x1, y1 = [int(v) for v in box]
    region = base.crop((x0, y0, x1, y1)).filter(ImageFilter.GaussianBlur(22))
    shade = Image.new("RGB", region.size, (14, 18, 30))
    region = Image.blend(region, shade, dark / 255)
    mask = Image.new("L", region.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, region.width - 1, region.height - 1], radius=radius, fill=255)
    base.paste(region, (x0, y0), mask)
    ImageDraw.Draw(base).rounded_rectangle([x0, y0, x1, y1], radius=radius, outline=(255, 255, 255), width=2)


def fit(img, max_w, max_h):
    s = min(max_w / img.width, max_h / img.height, 1.0)
    return img if s >= 1 else img.resize((int(img.width * s), int(img.height * s)), Image.LANCZOS)


class Composer:
    def __init__(self, work):
        d = json.load(open(os.path.join(work, "scenes.json"), encoding="utf-8"))
        self.work = work
        self.preview = False
        self.script, self.scenes, self.duration = d["script"], d["scenes"], d["duration"]
        cfg = dict(config.NURSING)
        # reuse the 2D painter for captions, cards, tables and quiz buttons
        self.p = R.Painter(self.script, cfg, self.scenes, [tuple(w) for w in d["words"]], self.duration)
        self.brand = cfg["channel"]
        for s in self.scenes:
            if s["kind"] == "hook":
                s["img_title3"] = shadowed(rich_text((s.get("hook") or s["title"]).upper(), 92, 880, path=BLACK, align="center",
                                                     stroke=5, spacing=1.06))
            if s["kind"] == "content":
                s["img_head3"] = shadowed(rich_text(s["heading"].upper(), 66, 860, path=BLACK, stroke=4))
                if s.get("img_diag"):
                    s["img_diag3"] = [fit(im, 900, 640) for im in s["img_diag"]]
            if s["kind"] in ("quiz", "outro"):
                s["img_opts3"] = [fit(o, 860, 128) for o in s["img_opts"]]

    def panel_bottom(self, s):
        """Lowest pixel of the panel at the top of the screen in this scene (0 = no panel)."""
        if s["kind"] == "content":
            head = s["img_head3"].height
            if s.get("img_diag3"):
                return PANEL_TOP + 140 + head + max(im.height for im in s["img_diag3"])
            return PANEL_TOP + 90 + head
        if s["kind"] == "quiz":
            return PANEL_TOP + 150 + s["img_q"].height + sum(o.height - 8 for o in s["img_opts3"])
        if s["kind"] == "outro":
            return PANEL_TOP + 120 + s["img_ch"].height + sum(o.height - 8 for o in s["img_opts3"])
        return 0

    def head_drop(self, s, wide):
        """How far (share of the frame height) the nurse must move down so the panel never covers his face."""
        head_top = 835 if wide else 375             # where his hair starts with the normal camera
        return round(max(0, self.panel_bottom(s) + 15 - head_top) / H, 4)

    def frame(self, t):
        i = min(int(t * FPS) + 1, int(self.duration * FPS))
        path = os.path.join(self.work, "frames", f"{i:05}.jpg")
        if not os.path.exists(path) and self.preview:      # preview before the render has finished
            have = sorted(os.listdir(os.path.join(self.work, "frames")))
            path = os.path.join(self.work, "frames", min(have, key=lambda n: abs(int(n[:5]) - i)))
        im = Image.open(path).convert("RGB")
        return im if im.size == (W, H) else im.resize((W, H), Image.LANCZOS)

    def draw(self, t):
        scene = self.scenes[0]
        for s in self.scenes:
            if s["start"] <= t:
                scene = s
        f = self.frame(t)
        lt = t - scene["start"]
        k = scene["kind"]
        acc = scene["accent"]
        if k == "hook":
            img = scene["img_title3"]
            a = ease_out_cubic(lt / 0.35)
            glass(f, (70, 1000, 1010, 1040 + img.height + 40))
            put(f, scene["img_badge"], W / 2, 1000, 1, anchor="cc")
            put(f, img, W / 2, 1060 + (1 - a) * 40, a, anchor="ct")
        elif k == "content":
            pts = [p for p in scene["points"] if t >= p["at"] - 0.05]
            cur = pts[-1] if pts else None
            head = scene["img_head3"]
            if scene.get("img_diag3"):
                states = scene["img_diag3"]
                n = len(states) - 1
                kk = min(len(pts), n)
                dimg = states[kk]
                if cur is not None and kk >= 1 and t - cur["at"] < 0.5:
                    pr = ease_out_cubic((t - cur["at"]) / 0.5)
                    dimg = fit(diagrams.draw(scene["diagram"], kk - 1, acc, pr), 900, 640)
                top, bottom = PANEL_TOP, PANEL_TOP + 60 + head.height + 30 + dimg.height + 50
                ent = ease_out_cubic(lt / 0.4)
                glass(f, (60, top - (1 - ent) * 40, 1020, bottom - (1 - ent) * 40))
                put(f, head, 110, top + 40, ent, anchor="lt")
                put(f, dimg, W / 2, top + 70 + head.height, ent, anchor="ct")
                if cur is not None:
                    put(f, cur["img_count"], 1000 - cur["img_count"].width, top + 44, 1, anchor="lt")
            else:
                sl = ease_out_cubic(lt / 0.35)
                put(f, scene["img_chip"], SAFE_L, PANEL_TOP, 1, anchor="lt")
                # heading under the chip, small enough to sit above his head
                glass(f, (SAFE_L - 20, PANEL_TOP + 70, SAFE_L + head.width + 30, PANEL_TOP + 90 + head.height), 30)
                put(f, head, SAFE_L + (1 - sl) * 80, PANEL_TOP + 80, sl, anchor="lt")
                if cur is not None:
                    pl = t - cur["at"]
                    cs = ease_out_back(pl / 0.35)
                    put(f, cur["img_card"], W / 2, 1160 + (1 - min(cs, 1)) * 60, min(1, pl / 0.2), anchor="ct")
                    put(f, cur["img_count"], 1000 - cur["img_count"].width, PANEL_TOP, 1, anchor="lt")
        elif k == "quiz":
            q = scene["img_q"]
            opts = scene["img_opts3"]
            h = 50 + 70 + q.height + 20 + sum(o.height - 8 for o in opts) + 30
            glass(f, (60, PANEL_TOP, 1020, PANEL_TOP + h))
            put(f, scene["img_badge"], W / 2, PANEL_TOP + 50, 1, ease_out_back(lt / 0.45) * (1 + 0.04 * math.sin(t * 8)))
            put(f, q, W / 2, PANEL_TOP + 100, 1, ease_out_back((lt - 0.1) / 0.45), anchor="ct")
            y = PANEL_TOP + 120 + q.height
            for i, o in enumerate(opts):
                oa = ease_out_cubic((t - scene["q_at"] - 0.5 - i * 0.3) / 0.3)
                put(f, o, W / 2 + (1 - oa) * 300, y, oa, anchor="ct")
                y += o.height - 8
            c = t - scene["countdown_at"]
            if c >= 0:       # countdown ring on his chest area, big and clear
                cx, cy, r = W / 2, max(1200, min(1370, PANEL_TOP + h + 370)), 95     # below his chin
                d = ImageDraw.Draw(f)
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(20, 22, 36), outline=WHITE, width=8)
                d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * clamp(c / COUNTDOWN), fill=ACCENTS[0], width=14)
                n = max(1, 3 - int(c / (COUNTDOWN / 3)))
                d.text((cx, cy), str(n), font=font(BLACK, 110), fill=WHITE, anchor="mm")
                put(f, scene["img_cta"], W / 2, cy + r + 20, clamp(c / 0.3), anchor="ct")
        else:
            opts = scene["img_opts3"]
            h = 60 + sum(o.height - 8 for o in opts) + 20 + scene["img_ch"].height + 40
            glass(f, (60, PANEL_TOP, 1020, PANEL_TOP + h))
            y = PANEL_TOP + 40
            for i, o in enumerate(opts):
                sc = 1.0
                if i == scene["answer"]:
                    sc = ease_out_back(lt / 0.45) * (1 + 0.02 * math.sin(t * 6))
                put(f, o, W / 2, y + o.height / 2, 1, sc)
                y += o.height - 8
            put(f, scene["img_ch"], W / 2, y + 20, 1, ease_out_back((lt - 0.4) / 0.4), anchor="ct")
            put(f, scene["img_follow"], W / 2, max(1240, PANEL_TOP + h + 380), 1, ease_out_back((lt - 0.6) / 0.5) * (1 + 0.06 * math.sin(t * 7)))
        cap, sc = self.p._caption(t)
        if cap is not None:
            put(f, cap, W / 2, CAP_Y, 1, sc)
        fl = t - scene["start"]
        if scene is not self.scenes[0] and 0 <= fl < 0.12:          # soft flash on each camera cut
            f = Image.blend(f, Image.new("RGB", (W, H), WHITE), 0.25 * (1 - fl / 0.12))
        d = ImageDraw.Draw(f)
        d.rounded_rectangle([SAFE_L, 52, SAFE_R, 62], radius=5, fill=(60, 62, 78))
        d.rounded_rectangle([SAFE_L, 52, SAFE_L + (SAFE_R - SAFE_L) * clamp(t / self.duration), 62],
                            radius=5, fill=acc)
        d.text((SAFE_L, 80), self.brand, font=font(BOLD, 32), fill=WHITE, stroke_width=2, stroke_fill=DARK)
        return f


def compose(work, out_path, only=None):
    c = Composer(work)
    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    if only is not None:                       # preview a single moment as PNG
        c.preview = True
        c.draw(only).save(out_path)
        return
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", os.path.join(work, "mix.wav"),
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
           "-shortest", "-movflags", "+faststart", os.path.abspath(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for i in range(int(c.duration * FPS)):
        proc.stdin.write(c.draw(i / FPS).tobytes())
    proc.stdin.close()
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    print("WROTE", out_path)


if __name__ == "__main__":
    a = sys.argv[1:]
    compose(a[0], a[1], float(a[2]) if len(a) > 2 else None)
