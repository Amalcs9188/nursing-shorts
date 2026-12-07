"""Daily nursing Shorts: pick the next unused topic, render it, upload it.

  python nursing_main.py --login          one-time: sign in and link your YouTube channel
  python nursing_main.py --list           show topics and which are done
  python nursing_main.py                  render the next topic (no upload)
  python nursing_main.py --upload         render the next topic and upload it now
  python nursing_main.py --schedule       keep the next days uploaded + scheduled  <- the daily task runs this
  python nursing_main.py --id 001-apgar-score [--upload]
"""
import argparse
import datetime
import glob
import json
import os
import re
import shutil
import sys
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)

import config                      # noqa: E402
from nursing import render         # noqa: E402

SCRIPTS = os.path.join(HERE, "nursing", "scripts")
DONE = os.path.join(HERE, "nursing_done.json")
LOG = os.path.join(HERE, "nursing_log.txt")


def log(msg):
    line = f"[{datetime.datetime.now():%Y-%m-%d %H:%M}] {msg}"
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_done():
    return json.load(open(DONE)) if os.path.exists(DONE) else {}


def save_done(d):
    json.dump(d, open(DONE, "w"), indent=2)


def all_scripts():
    out = []
    for p in sorted(glob.glob(os.path.join(SCRIPTS, "*.json"))):
        with open(p, encoding="utf-8") as f:
            out.append(json.load(f))
    # lower "priority" goes first (viral topics = 10, others = 50), then by id
    return sorted(out, key=lambda s: (s.get("priority", 50), s["id"]))


def next_script(done):
    for s in all_scripts():
        if not done.get(s["id"], {}).get("uploaded"):
            return s
    return None


def maybe_generate():
    """When the topic bank runs out, try to write a new script with the Claude API (optional)."""
    try:
        from nursing import generate
    except ImportError:
        return None
    return generate.new_script(SCRIPTS)


def _hashtag(text):
    words = re.findall(r"[A-Za-z0-9]+", text)
    return "#" + "".join(w[:1].upper() + w[1:] for w in words) if words else ""


def metadata(script):
    """Title, description and tags tuned for Shorts search and discovery."""
    topic_tags = []
    for t in script.get("tags", []):
        h = _hashtag(t)
        if h and h.lower() not in (x.lower() for x in config.NURSING_HASHTAGS + topic_tags):
            topic_tags.append(h)
    hashtags = (topic_tags[:4] + config.NURSING_HASHTAGS)[:14]       # >15 hashtags = YouTube ignores all
    title = script["title"]
    for extra in (" #nursing #shorts", " #shorts"):
        if len(title) + len(extra) <= 100:
            title += extra
            break
    hook = script.get("hook", "").rstrip(".!?")
    desc = (f"{hook}! " if hook else "") + script.get("description", script["title"]) + "\n\n"
    desc += ("📌 Save this for your exam and share it with your nursing batch.\n"
             "💬 Answer the quiz in the comments!\n"
             f"🔔 Follow {config.NURSING['channel']} for a new nursing topic every day.\n\n")
    desc += " ".join(hashtags)
    tags = list(dict.fromkeys(script.get("tags", []) + [h.lstrip("#") for h in config.NURSING_HASHTAGS]))
    while len(",".join(tags)) > 450:
        tags.pop()
    return title, desc, tags


def make(script, upload, publish_at=None, slot=None):
    done = load_done()
    os.makedirs(config.NURSING_OUT, exist_ok=True)
    out = os.path.join(config.NURSING_OUT, script["id"] + ".mp4")
    entry = done.get(script["id"], {})
    if not os.path.exists(out):
        log(f"rendering {script['id']}")
        work = os.path.join(config.NURSING_OUT, "_work_" + script["id"])
        dur = render.render(script, config.NURSING, out, work)
        shutil.rmtree(work, ignore_errors=True)
        log(f"rendered {out} ({dur:.1f}s)")
    entry["rendered"] = True
    title, desc, tags = metadata(script)
    with open(out[:-4] + ".txt", "w", encoding="utf-8") as f:
        f.write(title + "\n\n" + desc + "\n\nTags: " + ", ".join(tags))
    if upload:
        import uploader
        if not os.path.exists(uploader.TOKEN):
            log("NOT UPLOADED: YouTube not linked yet - run  python nursing_main.py --login  once")
            done[script["id"]] = entry
            save_done(done)
            return False
        vid = uploader.upload(out, title, desc, tags, category_id=config.NURSING_CATEGORY,
                              privacy=config.NURSING_PRIVACY, publish_at=publish_at)
        entry["uploaded"] = vid
        entry["date"] = datetime.date.today().isoformat()
        entry["slot"] = (slot or datetime.date.today()).isoformat()
        if publish_at:
            entry["publish_at"] = publish_at
        log(f"uploaded {script['id']} -> https://youtube.com/shorts/{vid}"
            + (f" (scheduled {publish_at})" if publish_at else ""))
    done[script["id"]] = entry
    save_done(done)
    return True


def schedule():
    """Keeps NURSING_SCHEDULE_AHEAD days of videos uploaded, each set to go public at NURSING_PUBLISH_TIME.

    If the PC was off for a few days, it simply fills the missing days again."""
    hh, mm = map(int, config.NURSING_PUBLISH_TIME.split(":"))
    today = datetime.date.today()
    done = load_done()
    slots = [datetime.date.fromisoformat(e["slot"]) for e in done.values() if e.get("slot")]
    day = max([today] + [d + datetime.timedelta(days=1) for d in slots])
    while day <= today + datetime.timedelta(days=config.NURSING_SCHEDULE_AHEAD):
        script = next_script(load_done()) or maybe_generate()
        if not script:
            log("no topics left - add scripts to nursing/scripts or set up nursing/generate.py")
            return
        when = datetime.datetime.combine(day, datetime.time(hh, mm)).astimezone()
        publish_at = None
        if when > datetime.datetime.now().astimezone() + datetime.timedelta(minutes=20):
            publish_at = when.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        if not make(script, True, publish_at, day):
            return
        day += datetime.timedelta(days=1)
    log("schedule full up to " + (day - datetime.timedelta(days=1)).isoformat())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--id")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--upload", action="store_true")
    ap.add_argument("--schedule", action="store_true", help="upload + schedule the next days (daily task)")
    ap.add_argument("--login", action="store_true", help="link your YouTube channel (opens a browser)")
    a = ap.parse_args()
    if a.login:
        import uploader
        uploader._service()
        print("YouTube linked. Daily uploads will now work.")
        return
    if a.schedule:
        try:
            schedule()
        except Exception:
            log("FAILED schedule\n" + traceback.format_exc())
            raise
        return
    done = load_done()
    if a.list:
        for s in all_scripts():
            st = done.get(s["id"], {})
            state = "UPLOADED" if st.get("uploaded") else "rendered" if st.get("rendered") else "-"
            print(f"{state:9} {st.get('slot', ''):10} {s['id']}")
        return
    if a.id:
        script = next((s for s in all_scripts() if s["id"] == a.id), None)
        if not script:
            sys.exit(f"no script {a.id}")
    else:
        script = next_script(done) or maybe_generate()
        if not script:
            log("no topics left - add scripts to nursing/scripts or set up nursing/generate.py")
            return
    try:
        make(script, a.upload)
    except Exception:
        log("FAILED " + script["id"] + "\n" + traceback.format_exc())
        raise


if __name__ == "__main__":
    main()
