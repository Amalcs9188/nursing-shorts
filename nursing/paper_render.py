"""Paper-cutout theme for the Shorts renderer, with the cartoon nurse explaining each point.

Same timeline, voice, captions timing and quiz as render.py; only the look changes:
cream paper background, cut-out stickers, text on white paper strips, tape labels, diagrams and
animations on taped 'screen' cards, and a nurse who waves, points, warns, thinks and lip-syncs.
"""
import math
import re

from PIL import Image, ImageDraw

from . import anim, diagrams, icons, nurse, paper
from .render import (BLACK, BOLD, COUNTDOWN, H, SAFE_L, SAFE_R, W, Painter, clamp, ease_out_back,
                     ease_out_cubic, emoji_img, put)

INK, RED = paper.INK, paper.RED
SCREEN = (24, 27, 42)
HILITE = (255, 222, 60)
WARN = re.compile(r"\b(never|don'?t|do not|stop|avoid|hold|danger|warning)\b", re.I)


class _Paper:
    def __init__(self, seed):
        self.img = paper.background(seed)

    def frame(self, *_):
        return self.img.copy()


def screen_card(img, pad=18, tape_on=True):
    """A white photo card with tape, holding a dark 'screen' with the image on it."""
    fr = paper._card_frame(img.width, img.height, pad, tape_on).copy()
    sh = 30                                           # shadow_under padding for (6,10) offset, blur 10
    d = ImageDraw.Draw(fr)
    d.rounded_rectangle([sh + pad, sh + pad, sh + pad + img.width, sh + pad + img.height], radius=18,
                        fill=SCREEN + (255,))
    fr.alpha_composite(img, (sh + pad, sh + pad))
    if tape_on:                                       # tape again on top so it overlaps the screen
        tw = int(min(220, (img.width + pad * 2) * 0.35))
        t = Image.new("RGBA", (tw, 46), (235, 225, 190, 200)).rotate(-4, resample=Image.BICUBIC, expand=True)
        fr.alpha_composite(t, ((fr.width - t.width) // 2, 4))
    return fr


def fit(img, bw, bh):
    sc = min(bw / img.width, bh / img.height, 1.0)
    if sc < 1:
        img = img.resize((max(1, int(img.width * sc)), max(1, int(img.height * sc))), Image.BILINEAR)
    return img


def sticker_icon(v, size, accent, rot=0.0):
    if icons.available(v):
        im = paper.colour_icon(f"{icons.ICON_DIR}/{v}.png", size, accent)
    else:
        im = emoji_img(v, size)
    return paper.sticker(im, 16, rot)


def bubble(content, tail="left"):
    """White comic speech bubble around content, with a tail pointing at the nurse."""
    pad, tail_w = 30, 46
    w, h = content.width + pad * 2, content.height + pad * 2
    img = Image.new("RGBA", (w + tail_w + 16, h + 22), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x0 = tail_w
    # soft paper shadow
    d.rounded_rectangle([x0 + 8, 12, x0 + w + 8, h + 12], radius=34, fill=(0, 0, 0, 45))
    d.rounded_rectangle([x0, 0, x0 + w, h], radius=34, fill=(255, 255, 255, 255), outline=INK + (255,), width=6)
    ty = h * 0.62
    d.polygon([(x0 + 4, ty - 26), (2, ty + 30), (x0 + 4, ty + 12)], fill=(255, 255, 255, 255))
    d.line([(x0 + 2, ty - 26), (2, ty + 30), (x0 + 2, ty + 12)], fill=INK + (255,), width=6, joint="curve")
    img.alpha_composite(content, (x0 + pad, pad))
    return img


def option_strip(text, state):
    w = SAFE_R - SAFE_L - 60
    if state == "right":
        txt = paper.text_img(text, 48, w - 70, colour=(255, 255, 255), hi=(255, 255, 255))
        content = Image.new("RGBA", (txt.width + 70, txt.height), (0, 0, 0, 0))
        ImageDraw.Draw(content).line([(6, 30), (22, 48), (50, 12)], fill=(255, 255, 255), width=10, joint="curve")
        content.alpha_composite(txt, (70, 0))
        return paper.strip(content, (30, 16), 0, fill=paper.GREEN)
    content = paper.text_img(text, 48, w, colour=(150, 146, 138) if state == "wrong" else INK)
    img = paper.strip(content, (30, 16), 0)
    if state == "wrong":
        img.putalpha(img.getchannel("A").point(lambda v: v * 6 // 10))
    return img


class PaperPainter(Painter):
    def __init__(self, script, cfg, scenes, words, duration):
        super().__init__(script, cfg, scenes, words, duration)
        self.bg = _Paper(sum(map(ord, script["id"])))
        self.speech = [(a, b) for a, b, *_ in self.words]
        self._plan_poses()

    # ---------------------------------------------------------------- nurse
    def _plan_poses(self):
        ev, flip = [], 0
        for s in self.scenes:
            k = s["kind"]
            if k == "hook":
                ev += [(s["start"], "wave"), (s["start"] + 1.0, "explain")]
            elif k == "content":
                ev.append((s["start"], "explain"))
                for p in s["points"]:
                    if WARN.search(p["text"]) or p["emoji"] == "alert":
                        pose = "stop"
                    else:
                        pose = ("point", "explain")[flip % 2]
                        flip += 1
                    ev.append((p["at"], pose))
            elif k == "quiz":
                ev.append((s["start"], "think"))
            else:
                ev += [(s["start"], "thumbs"), (s["start"] + 1.4, "wave")]
        self.poses = ev

    def _nurse(self, t):
        prev, cur, since = "idle", "idle", 9.0
        for at, p in self.poses:
            if at <= t:
                prev, cur, since = cur, p, t - at
        k = ease_out_cubic(since / 0.25)
        pose = nurse.blend_pose(prev, cur, k) if k < 1 else nurse.POSES[cur]
        mouth = 0.0
        for a, b in self.speech:
            if a - 0.02 <= t <= b:
                # open/close about 6 syllables a second with uneven heights, shut at word ends
                ph = (t - a) * 6.2 * math.pi
                env = min(1.0, (t - a + 0.02) / 0.05, (b - t) / 0.06)
                mouth = max(0.0, env) * (0.35 + 0.65 * abs(math.sin(ph)) * (0.7 + 0.3 * math.sin(t * 23 + a)))
                break
        blink = (t + 0.7) % 3.3 < 0.12
        return cur, pose, mouth, blink

    def _draw_nurse(self, f, t, x, y, scale):
        name, pose, mouth, blink = self._nurse(t)
        im = nurse.draw(name, mouth, blink, t, pose=pose, scale=scale)
        put(f, im, x, y + 6 * math.sin(t * 2.2), anchor="lt")

    def _camera(self, t, scene):
        """Base camera plus a small punch on every new point and a slow push-in while it is explained,
        so something on screen moves every couple of seconds."""
        z, dx, dy = super()._camera(t, scene)
        if scene["kind"] == "content":
            for p in reversed(scene["points"]):
                if t >= p["at"]:
                    d = t - p["at"]
                    if d < 0.25:
                        z += 0.035 * (1 - ease_out_cubic(d / 0.25))
                    z += 0.025 * min(1.0, d / 3.0)
                    break
        return z, dx, dy

    # ---------------------------------------------------------------- assets
    def _prepare(self, s):
        i = self.scenes.index(s)
        s["accent"] = acc = paper.ACCENTS[i % len(paper.ACCENTS)]
        s["img_chip"] = paper.tape(self.topic, acc, size=32, rot=-2.0)
        k = s["kind"]
        if k == "hook":
            s["img_badge"] = paper.tape(self.cfg["badge"], INK, size=34, rot=2.0)
            s["img_title"] = paper.strip(paper.text_img((s.get("hook") or s["title"]).upper(), 88, 860, align="center",
                                                        spacing=1.05), (34, 18), -2.0)
            s["img_emoji"] = sticker_icon(s["emoji"], 300, acc, 6)
            s["img_quiz_tease"] = paper.tape("QUIZ AT THE END!", paper.ACCENTS[2], size=40, rot=4.0)
        elif k == "content":
            s["img_head"] = paper.strip(paper.text_img(s["heading"].upper(), 64, 820, spacing=1.05),
                                        (28, 12), -1.5)
            s["img_emoji_head"] = sticker_icon(s["emoji"], 280, acc, -5)
            top = 205 + s["img_head"].height + 10
            s["anim_top"] = top
            if s.get("diagram"):
                box_w, box_h = SAFE_R - SAFE_L + 10, 1010 - top - 60
                states = []
                for kk in range(-1, len(s["diagram"]["items"])):
                    states.append(screen_card(fit(diagrams.draw(s["diagram"], kk, acc), box_w, box_h)))
                s["img_diag"] = states
                s["diag_y"] = top + (1010 - top) / 2
                s["diag_box"] = (box_w, box_h)
            for j, p in enumerate(s["points"]):
                spec = p.get("anim") or (None if s.get("diagram") else anim.AUTO.get(p["emoji"]))
                p["anim_spec"] = spec if spec and anim.valid(spec) else None
                p["img_card"] = paper.strip(paper.text_img(p["text"], 46, 820, hi=acc), (30, 14), 1.0)
                if s.get("img_diag"):
                    p["img_bubble"] = bubble(paper.text_img(p["text"], 46, 470, hi=acc))
                p["img_emoji"] = sticker_icon(p["emoji"], 270, acc, (-6, 5)[j % 2])
                p["img_count"] = paper.tape(f"{j + 1}/{len(s['points'])}", INK, size=28, rot=3.0)
        elif k == "quiz":
            s["img_badge"] = paper.tape("QUICK QUIZ", RED, size=46, rot=-3.0)
            s["img_q"] = paper.strip(paper.text_img(s["question"], 58, 860, align="center"), (30, 16), 1.0)
            s["img_opts"] = [option_strip(o, "normal") for o in s["options"]]
            s["img_cta"] = paper.tape("Comment your answer!", acc, size=36, rot=-2.0)
        else:
            s["img_opts"] = [option_strip(o, "right" if j == s["answer"] else "wrong")
                             for j, o in enumerate(s["options"])]
            s["img_follow"] = paper.tape("  FOLLOW  ", RED, size=60, rot=-3.0)
            s["img_ch"] = paper.strip(paper.text_img(self.brand, 52, 860, align="center"), (30, 12), -1.0)
            s["img_sub"] = paper.text_img("New nursing topic every day", 40, 900, colour=(90, 86, 80),
                                          path=BOLD, align="center")

    # sticker with its own motion and red 'pop' doodles
    def _icon(self, f, img, icon, x, y, t, lt, appear, accent):
        if appear <= 0.01:
            return
        sc, rot, dx, dy = anim.motion(anim.behaviour(icon), t, lt)
        size = int(img.width * 1.5)
        dd = paper.doodles(size, lt - 0.15, RED, 7, seed=hash(icon) % 1000)
        put(f, dd, x + dx, y + dy, min(1.0, appear))
        put(f, img, x + dx, y + dy, 1, appear * sc, rot=rot)

    # ---------------------------------------------------------------- captions
    def _caption_img(self, gi, act):
        key = (gi, act)
        if key in self._cap:
            return self._cap[key]
        g = self.groups[gi]
        parts = [re.sub(r"[.,?!:;]+$", "", w).upper() for _, _, w, _ in g]
        size = 96
        while True:
            fnt = paper.font(BLACK, size)
            sp = fnt.getlength(" ")
            widths = [fnt.getlength(p) for p in parts]
            if sum(widths) + sp * (len(parts) - 1) <= 860 or size <= 60:
                break
            size -= 6
        tw = int(sum(widths) + sp * (len(parts) - 1)) + 20
        img = Image.new("RGBA", (tw, int(size * 1.25)), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        x = 10
        for i, p in enumerate(parts):
            if i == act:
                d.rectangle([x - 6, size * 0.38, x + widths[i] + 6, size * 1.12], fill=HILITE + (255,))
            d.text((x, size * 0.05), p, font=fnt, fill=RED if g[i][3] else INK)
            x += widths[i] + sp
        img = paper.strip(img, (22, 8), (-1.5, 1.2, -0.6)[gi % 3])
        self._cap[key] = img
        return img

    # ---------------------------------------------------------------- frame
    def draw(self, t):
        scene = self.scenes[0]
        for s in self.scenes:
            if s["start"] <= t:
                scene = s
        f = self.bg.frame()
        self._scene(f, scene, t)
        k = scene["kind"]
        big = k == "hook" or (k == "content" and not scene.get("img_diag"))
        if big:
            if k == "hook":
                self._draw_nurse(f, t, -80, 700, 0.92)
            else:
                self._draw_nurse(f, t, -80, scene["anim_top"] - 10, 0.86)
        elif k == "content":
            # table scenes: bigger nurse bottom-left, the current point in a speech bubble beside him
            self._draw_nurse(f, t, -70, 1130, 0.8)
            pts = [p for p in scene["points"] if t >= p["at"] - 0.05]
            if pts and pts[-1].get("img_bubble") is not None:
                b = pts[-1]["img_bubble"]
                pl = t - pts[-1]["at"]
                put(f, b, 370, 1190, 1, ease_out_back(pl / 0.4) * (1 + 0.012 * math.sin(t * 3)), anchor="lt")
        else:
            self._draw_nurse(f, t, -60, 1150, 0.6)
        cap, sc = self._caption(t)
        if cap is not None:
            y = {"hook": 1440, "content": 1160}.get(k, 1460)
            if scene.get("img_diag"):
                y = 1080
            put(f, cap, W / 2 + (60 if not big and k != "content" else 0), y, 1, sc)
        z, dx, dy = self._camera(t, scene)
        if z > 1.003 or abs(dx) + abs(dy) > 0.5:
            cw, ch = W / z, H / z
            x0, y0 = (W - cw) / 2 + dx, (H - ch) / 2 + dy
            f = f.resize((W, H), Image.BILINEAR, box=(x0, y0, x0 + cw, y0 + ch))
        fl = t - scene["start"]
        if scene is not self.scenes[0] and 0 <= fl < 0.14:
            f = Image.blend(f, Image.new("RGB", (W, H), paper.PAPER), 0.5 * (1 - fl / 0.14))
        d = ImageDraw.Draw(f)
        d.rounded_rectangle([SAFE_L, 52, SAFE_R, 60], radius=4, fill=(210, 204, 192))
        d.rounded_rectangle([SAFE_L, 52, SAFE_L + (SAFE_R - SAFE_L) * clamp(t / self.duration), 60],
                            radius=4, fill=RED)
        d.text((SAFE_L, 76), self.brand, font=paper.font(BOLD, 32), fill=(70, 66, 60))
        return f

    def _scene(self, f, s, t):
        lt = t - s["start"]
        k = s["kind"]
        acc = s["accent"]
        if k == "hook":
            punch = 1 + 0.08 * (1 - ease_out_cubic(lt / 0.3))
            put(f, s["img_badge"], W / 2, 190, 1, punch)
            put(f, s["img_title"], W / 2, 250, 1, punch, anchor="ct")
            ty = 250 + s["img_title"].height + 10
            put(f, s["img_quiz_tease"], W / 2 + 170, ty + 30, 1, punch * (1 + 0.04 * math.sin(t * 6)))
            self._icon(f, s["img_emoji"], s["emoji"], 770, max(990, ty + 330), t, lt, punch, acc)
        elif k == "content":
            put(f, s["img_chip"], SAFE_L - 10, 130, 1, anchor="lt")
            sl = ease_out_cubic(lt / 0.35)
            put(f, s["img_head"], SAFE_L - 30 + (1 - sl) * 120, 200, sl, anchor="lt")
            pts = [p for p in s["points"] if t >= p["at"] - 0.05]
            cur = pts[-1] if pts else None
            if cur is not None:
                put(f, cur["img_count"], SAFE_R - cur["img_count"].width + 20, 128, 1, anchor="lt")
            top = s["anim_top"]
            if s.get("img_diag"):
                n = len(s["img_diag"]) - 1
                kk = min(len(pts), n)
                ent = ease_out_back((lt - 0.1) / 0.45)
                if kk >= 1 and len(pts) <= n and cur is not None and t - cur["at"] < 0.5:
                    pr = ease_out_cubic((t - cur["at"]) / 0.5)
                    im = screen_card(fit(diagrams.draw(s["diagram"], kk - 1, acc, pr), *s["diag_box"]))
                    put(f, im, W / 2, s["diag_y"], 1, ent)
                else:
                    put(f, s["img_diag"][kk], W / 2, s["diag_y"], 1, ent)
                return
            vx, vy = 730, top + (1040 - top) / 2
            if cur is None:
                self._icon(f, s["img_emoji_head"], s["emoji"], vx, vy, t, lt, ease_out_back((lt - 0.1) / 0.45), acc)
                return
            pl = t - cur["at"]
            if cur["anim_spec"]:
                im = fit(anim.full_frame(cur["anim_spec"], t, pl, acc), 540, 1040 - top - 90)
                put(f, screen_card(im, 14), vx, vy, 1, ease_out_back(pl / 0.4))
            else:
                self._icon(f, cur["img_emoji"], cur["emoji"], vx, vy, t, pl, ease_out_back(pl / 0.4), acc)
            cs = ease_out_cubic(pl / 0.3)
            put(f, cur["img_card"], W / 2, 1270 + (1 - cs) * 80, cs, anchor="ct")
        elif k == "quiz":
            put(f, s["img_badge"], W / 2, 200, 1, ease_out_back(lt / 0.45) * (1 + 0.04 * math.sin(t * 8)))
            put(f, s["img_q"], W / 2, 270, 1, ease_out_back((lt - 0.1) / 0.45), anchor="ct")
            y = 290 + s["img_q"].height + 10
            for i, o in enumerate(s["img_opts"]):
                oa = ease_out_cubic((t - s["q_at"] - 0.5 - i * 0.3) / 0.3)
                put(f, o, W / 2 + (1 - oa) * 300, y, oa, anchor="ct", rot=(-0.8, 0.6)[i % 2])
                y += o.height - 8
            c = t - s["countdown_at"]
            if c >= 0:
                cx, cy, r = W / 2 + 140, y + 110, 84
                d = ImageDraw.Draw(f)
                d.ellipse([cx - r + 6, cy - r + 10, cx + r + 6, cy + r + 10], fill=(190, 182, 168))
                d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 255, 255), outline=INK, width=6)
                d.arc([cx - r, cy - r, cx + r, cy + r], -90, -90 + 360 * clamp(c / COUNTDOWN), fill=RED, width=14)
                cs_ = c / (COUNTDOWN / 3)
                n = max(1, 3 - int(cs_))
                fs = int(100 * (1 + 0.25 * (1 - ease_out_cubic((cs_ - int(cs_)) / 0.25))))
                d.text((cx, cy), str(n), font=paper.font(BLACK, fs), fill=INK, anchor="mm")
                put(f, s["img_cta"], cx, cy + r + 20, clamp(c / 0.3), anchor="ct")
        else:
            y = 220
            for i, o in enumerate(s["img_opts"]):
                sc = 1.0
                if i == s["answer"]:
                    sc = ease_out_back(lt / 0.45) * (1 + 0.02 * math.sin(t * 6))
                put(f, o, W / 2, y + o.height / 2, 1, sc)
                y += o.height - 8
            y += 30
            put(f, s["img_ch"], W / 2, y, 1, ease_out_back((lt - 0.4) / 0.4), anchor="ct")
            put(f, s["img_sub"], W / 2, y + s["img_ch"].height + 10, ease_out_cubic((lt - 0.5) / 0.4), anchor="ct")
            put(f, s["img_follow"], W / 2 + 150, y + s["img_ch"].height + 170, 1,
                ease_out_back((lt - 0.6) / 0.5) * (1 + 0.06 * math.sin(t * 7)))
