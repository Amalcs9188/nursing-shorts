"""Daily 3D nursing Short (the second video of the day, different topic from the 6 PM one).

  python -m nursing3d.main3d prepare WORK            pick the next 3D topic, make voice + timeline
  (Blender renders WORK/frames on many servers: nursing3d/render3d.py)
  python -m nursing3d.main3d finish WORK [--upload]  captions/tables/sound -> mp4, upload + schedule

Progress is kept in nursing3d_done.json. Videos go public at PUBLISH_TIME (India time).
"""
import datetime
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
import config  # noqa: E402

DONE = os.path.join(ROOT, "nursing3d_done.json")
SCRIPTS = os.path.join(HERE, "scripts")
OUT = os.path.join(ROOT, "output", "nursing3d")
PUBLISH_TIME = os.environ.get("PUBLISH_TIME_3D", "12:00")     # 12 PM IST; the 2D video is at 6 PM
AHEAD = 2            # days of videos kept uploaded ahead, so a late or skipped GitHub run never leaves a gap


def log(msg):
    line = f"{datetime.datetime.now():%Y-%m-%d %H:%M} 3D {msg}"
    print(line, flush=True)
    with open(os.path.join(ROOT, "nursing_log.txt"), "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_done():
    return json.load(open(DONE, encoding="utf-8")) if os.path.exists(DONE) else {}


def save_done(d):
    json.dump(d, open(DONE, "w", encoding="utf-8"), indent=1)


def topics_2d():
    """Topics of the 6 PM videos, so the 3D video never repeats one."""
    out = set()
    for p in glob.glob(os.path.join(ROOT, "nursing", "scripts", "*.json")):
        s = json.load(open(p, encoding="utf-8"))
        out.add(s.get("topic", "").strip().lower())
        out.add(s.get("title", "").strip().lower())
    return out - {""}


def next_script():
    done, used = load_done(), topics_2d()
    for p in sorted(glob.glob(os.path.join(SCRIPTS, "*.json"))):
        s = json.load(open(p, encoding="utf-8"))
        if done.get(s["id"], {}).get("uploaded"):
            continue
        if s.get("topic", "").strip().lower() in used or s["title"].strip().lower() in used:
            log(f"skip {s['id']}: same topic as a 6 PM video")
            continue
        return s, p
    return None, None


def next_slot():
    """First day (from today) with no 3D video yet, at PUBLISH_TIME; today only if there is time left."""
    hh, mm = map(int, PUBLISH_TIME.split(":"))
    taken = {e["slot"] for e in load_done().values() if e.get("slot")}
    day = datetime.date.today()
    while True:
        when = datetime.datetime.combine(day, datetime.time(hh, mm)).astimezone()
        if day.isoformat() not in taken and when > datetime.datetime.now().astimezone() + datetime.timedelta(minutes=20):
            return day, when.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        day += datetime.timedelta(days=1)


def needed():
    """True while the next free slot is within the days we keep filled."""
    return next_slot()[0] <= datetime.date.today() + datetime.timedelta(days=AHEAD)


def prepare(work):
    from nursing3d import prepare as P
    script, path = next_script()
    if not script:
        # topic bank used up: Gemini writes a new, fact-checked topic (never one of the 6 PM topics)
        from nursing import generate
        new = generate.new_script(SCRIPTS, id_prefix="3d", extra=generate.EXTRA_3D)
        if new:
            log(f"Gemini wrote a new 3D topic: {new['id']} ({new['title']})")
            script, path = next_script()
    if not script:
        log("no 3D topics left and no new one could be written - add scripts to nursing3d/scripts")
        sys.exit(1)
    P.build(path, work)
    with open(os.path.join(work, "id.txt"), "w") as f:
        f.write(script["id"])
    log(f"prepared {script['id']} ({script['title']})")


def finish(work, upload):
    from nursing3d import compose
    import nursing_main
    sid = open(os.path.join(work, "id.txt")).read().strip()
    script = json.load(open(os.path.join(work, "scenes.json"), encoding="utf-8"))["script"]
    os.makedirs(OUT, exist_ok=True)
    out = os.path.join(OUT, sid + ".mp4")
    compose.compose(work, out)
    title, desc, tags = nursing_main.metadata(script)
    with open(out[:-4] + ".txt", "w", encoding="utf-8") as f:
        f.write(title + "\n\n" + desc + "\n\nTags: " + ", ".join(tags))
    log(f"rendered {out}")
    if not upload:
        return
    import uploader
    day, publish_at = next_slot()
    vid = uploader.upload(out, title, desc, tags, category_id=config.NURSING_CATEGORY,
                          privacy=config.NURSING_PRIVACY, publish_at=publish_at)
    done = load_done()
    done[sid] = dict(uploaded=vid, date=datetime.date.today().isoformat(), slot=day.isoformat(), publish_at=publish_at)
    save_done(done)
    log(f"uploaded {sid} -> https://youtube.com/shorts/{vid} (scheduled {publish_at})")


if __name__ == "__main__":
    cmd, work = sys.argv[1], sys.argv[2]
    if cmd == "prepare":
        prepare(work)
    elif cmd == "finish":
        finish(work, "--upload" in sys.argv)
    elif cmd == "next":
        s, _ = next_script()
        print(s["id"] if s else "none")
    elif cmd == "need":
        print("true" if needed() else "false")
