"""Records each line in tools/ml_lines.json with Gemini text-to-speech -> voice_lines/<id>.wav (24 kHz mono).
Manual test tool for the Malayalam channel; uploads nothing."""
import json
import os
import time
import urllib.error
import wave

from voice_test import call_styled

os.makedirs("voice_lines", exist_ok=True)
LINES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ml_lines.json")
key = (os.environ.get("GEMINI_TTS_KEY") or os.environ["GEMINI_API_KEY"]).strip().strip("\"'")
for ln in json.load(open(LINES, encoding="utf-8")):
    for attempt in range(4):
        try:
            pcm = call_styled(key, ln["voice"], f"{ln['style']}:\n\n{ln['text']}")
            break
        except urllib.error.HTTPError as e:
            print(ln["id"], "HTTP", e.code, e.read().decode()[:150])
            time.sleep(20 * (attempt + 1))
    else:
        raise SystemExit(f"line {ln['id']} failed")
    with wave.open(f"voice_lines/{ln['id']}.wav", "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(24000)
        f.writeframes(pcm)
    print("OK", ln["id"], ln["voice"], round(len(pcm) / 48000, 1), "s")
