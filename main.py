import argparse
import json
import os
import config
import trending
import clipper

DONE = "done.json"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--upload", action="store_true",
                    help="upload clips (otherwise just save them to output/)")
    args = ap.parse_args()

    done = set(json.load(open(DONE))) if os.path.exists(DONE) else set()
    os.makedirs(config.OUT_DIR, exist_ok=True)
    made = 0
    for c in trending.get_candidates():
        if made >= config.CLIPS_PER_RUN:
            break
        if c["id"] in done:
            continue
        print("Processing:", c["title"])
        work = os.path.join("work", c["id"])
        try:
            src, info = clipper.download(c["id"], work)
            out = os.path.join(config.OUT_DIR, f"{c['id']}.mp4")
            clipper.make_short(src, clipper.pick_start(info), out, work)
        except Exception as e:
            print("  skipped:", e)
            continue
        if args.upload:
            import uploader
            desc = (f"Source: {c['title']} by {c['channel']}\n"
                    f"https://www.youtube.com/watch?v={c['id']}\n\n"
                    "All credit to the original creator.")
            print("  uploaded: https://youtu.be/" + uploader.upload(out, c["title"], desc))
        done.add(c["id"])
        made += 1
    json.dump(sorted(done), open(DONE, "w"))


if __name__ == "__main__":
    main()
