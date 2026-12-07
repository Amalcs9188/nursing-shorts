import os
import subprocess
import yt_dlp
import config


def download(video_id, workdir):
    os.makedirs(workdir, exist_ok=True)
    opts = {"format": "bv*[height<=1080]+ba/b[height<=1080]", "merge_output_format": "mp4",
            "outtmpl": os.path.join(workdir, "%(id)s.%(ext)s"), "quiet": True}
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(f"https://www.youtube.com/watch?v={video_id}", download=True)
    return os.path.join(workdir, f"{video_id}.mp4"), info


def pick_start(info):
    """Use YouTube's 'most replayed' heatmap when available, else the 20% mark."""
    dur = info.get("duration") or 0
    heat = info.get("heatmap")
    if heat:
        best = max(heat, key=lambda h: h["value"])
        start = (best["start_time"] + best["end_time"]) / 2 - config.CLIP_SECONDS / 2
    else:
        start = dur * 0.2
    return max(0, min(start, max(0, dur - config.CLIP_SECONDS)))


# ---------- captions: word-by-word highlighted, TikTok/Shorts style ----------

def _ass_time(s):
    return f"{int(s // 3600)}:{int(s % 3600 // 60):02}:{int(s % 60):02}.{int(s % 1 * 100):02}"


def build_ass(words, path, group=3):
    """words: list of (start, end, text). Shows `group` words at a time, active word in yellow."""
    header = (
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding\n"
        "Style: Default,Arial,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,"
        "-1,0,0,0,100,100,0,0,1,6,2,2,60,60,520,1\n\n"
        "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )
    lines = []
    for g in range(0, len(words), group):
        chunk = words[g:g + group]
        for i, (s, e, _) in enumerate(chunk):
            end = chunk[i + 1][0] if i + 1 < len(chunk) else e
            text = " ".join(
                (r"{\c&H00FFFF&}%s{\c&HFFFFFF&}" % w.upper()) if j == i else w.upper()
                for j, (_, _, w) in enumerate(chunk))
            lines.append(f"Dialogue: 0,{_ass_time(s)},{_ass_time(end)},Default,,0,0,0,,{text}")
    with open(path, "w", encoding="utf-8") as f:
        f.write(header + "\n".join(lines) + "\n")


def transcribe_words(src, start, workdir):
    from faster_whisper import WhisperModel
    audio = os.path.join(workdir, "_audio.wav")
    subprocess.run(["ffmpeg", "-y", "-ss", str(start), "-t", str(config.CLIP_SECONDS),
                    "-i", os.path.abspath(src), "-vn", "-ar", "16000", "-ac", "1", audio],
                   check=True, capture_output=True)
    segs, _ = WhisperModel("base", compute_type="int8").transcribe(audio, word_timestamps=True)
    return [(w.start, w.end, w.word.strip()) for s in segs for w in (s.words or []) if w.word.strip()]


# ---------- edit ----------

def make_short(src, start, out, workdir, dur=None):
    dur = dur or config.CLIP_SECONDS
    fade = 0.35
    if config.REFRAME == "blur":
        # full frame kept sharp in the middle, blurred zoomed copy fills the rest
        vf = ("[0:v]split[a][b];"
              "[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=40:6[bg];"
              "[b]scale=1080:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2[v0]")
    else:
        vf = "[0:v]crop=ih*9/16:ih,scale=1080:1920[v0]"

    vf += f";[v0]fade=t=in:d={fade},fade=t=out:st={dur - fade}:d={fade}"
    words = transcribe_words(src, start, workdir) if config.BURN_CAPTIONS else []
    if words:
        build_ass(words, os.path.join(workdir, "captions.ass"))
        # ffmpeg runs inside workdir so the filter needs no Windows path escaping
        vf += ",ass=captions.ass"
    vf += "[v]"

    af = (f"loudnorm=I=-14:TP=-1.5:LRA=11,afade=t=in:d={fade},"
          f"afade=t=out:st={dur - fade}:d={fade}")
    cmd = ["ffmpeg", "-y", "-ss", str(start), "-t", str(dur), "-i", os.path.abspath(src),
           "-filter_complex", vf, "-map", "[v]", "-map", "0:a?", "-af", af,
           "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-r", "30", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
           os.path.abspath(out)]
    subprocess.run(cmd, check=True, cwd=workdir)
