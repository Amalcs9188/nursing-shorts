"""Step 1 of the 3D video: voice + timeline.

  python -m nursing3d.prepare nursing3d/scripts/3d001.json build3d/

Writes into the work folder:
  mix.wav        voice + sound effects (+ music if any)
  timeline.json  everything Blender needs per frame (mouth, gestures, blinks, nods, camera shots)
  scenes.json    scenes/words/duration for the compositing step
"""
import json
import os
import random
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import config  # noqa: E402
from nursing import audio, render  # noqa: E402

FPS = 30
GESTURES = ["explain", "explain_r", "explain", "explain_l"]


def mouth_curve(clips, duration):
    """Mouth opening 0..1 per video frame from the loudness of the voice."""
    n = int(duration * audio.SR)
    v = np.zeros(n, dtype=np.float32)
    for start, clip in clips:
        s = int(start * audio.SR)
        v[s:s + len(clip)] += clip[:max(0, n - s)]
    hop = audio.SR // FPS
    frames = int(duration * FPS)
    rms = np.array([np.sqrt(np.mean(v[i * hop:(i + 1) * hop] ** 2) + 1e-12) for i in range(frames)])
    ref = np.percentile(rms[rms > 0.01], 90) if np.any(rms > 0.01) else 1.0
    m = np.clip((rms / ref) ** 0.75, 0, 1)
    m[rms < 0.012] = 0
    # a little smoothing (jaws don't teleport) but keep syllable flaps
    sm = np.convolve(m, [0.25, 0.5, 0.25], mode="same")
    return [round(float(x), 3) for x in sm]


def shot_for(scene):
    if scene["kind"] in ("quiz", "outro") or scene.get("diagram"):
        return "wide"
    return "close"


def build(script_path, work):
    os.makedirs(work, exist_ok=True)
    script = json.load(open(script_path, encoding="utf-8"))
    cfg = dict(config.NURSING)
    scenes, clips, words, duration = render.build_timeline(script, cfg, work)
    rnd = random.Random(script["id"])

    # sound: same effects as the 2D videos
    sfx = {
        "whoosh": [s["start"] for s in scenes[1:]],
        "pop": [p["at"] for s in scenes if s["kind"] == "content" for p in s["points"]],
        "tick": [s["countdown_at"] + i * 0.5 for s in scenes if s["kind"] == "quiz"
                 for i in range(int(render.COUNTDOWN / 0.5))],
        "ding": [s["start"] + 0.1 for s in scenes if s["kind"] == "outro"],
    }
    audio.mix(duration, clips, sfx, os.path.join(work, "mix.wav"), music_dir=cfg.get("music_dir"), seed=script["id"])

    # gestures: a new hand gesture on every point, calm hands for the quiz
    poses = [(0.0, "idle"), (0.35, "explain_r")]
    gi = 0
    for s in scenes:
        if s["kind"] == "content":
            for p in s["points"]:
                poses.append((max(0.0, p["at"] - 0.25), GESTURES[gi % len(GESTURES)]))
                gi += 1
        elif s["kind"] == "quiz":
            poses.append((s["start"], "idle"))
        elif s["kind"] == "outro":
            poses.append((s["start"] + 0.2, "explain"))

    # blinks every 2.5-5 s; nods on the words that are highlighted / each new point
    blinks, t = [], 1.2
    while t < duration:
        blinks.append(round(t, 2))
        t += rnd.uniform(2.5, 5.0)
    nods = [p["at"] for s in scenes if s["kind"] == "content" for p in s["points"]]
    json.dump(dict(script=script, scenes=scenes, words=words, duration=duration),
              open(os.path.join(work, "scenes.json"), "w"))
    # camera per scene; the nurse is framed lower when a tall table or quiz panel needs the space
    from nursing3d.compose import Composer
    c = Composer(work)
    shots = []
    for i, (s, cs) in enumerate(zip(scenes, c.scenes)):
        kind = shot_for(s)
        shots.append((s["start"] if i else 0.0, kind, c.head_drop(cs, kind == "wide")))

    tl = dict(fps=FPS, frames=int(duration * FPS), duration=duration, mouth=mouth_curve(clips, duration),
              poses=poses, blinks=blinks, nods=nods, shots=shots)
    json.dump(tl, open(os.path.join(work, "timeline.json"), "w"))
    print(f"prepared {duration:.1f}s, {tl['frames']} frames")
    return tl


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
