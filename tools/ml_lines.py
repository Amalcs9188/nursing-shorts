"""Records the conversation in tools/ml_lines.json with Gemini two-speaker text-to-speech, in ONE request
(the free plan allows only a few voice requests a minute) -> voice_lines/dialogue.wav (24 kHz mono).
Manual test tool for the Malayalam channel; uploads nothing."""
import base64
import json
import os
import time
import urllib.error
import urllib.request
import wave

HERE = os.path.dirname(os.path.abspath(__file__))
spec = json.load(open(os.path.join(HERE, "ml_lines.json"), encoding="utf-8"))
key = (os.environ.get("GEMINI_TTS_KEY") or os.environ["GEMINI_API_KEY"]).strip().strip("\"'")
prompt = spec["direction"] + "\n\n" + "\n".join(f"{ln['speaker']}: {ln['text']}" for ln in spec["lines"])
body = {"contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"multiSpeakerVoiceConfig": {
            "speakerVoiceConfigs": [{"speaker": s, "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": v}}}
                                    for s, v in spec["voices"].items()]}}}}
for attempt in range(5):
    try:
        req = urllib.request.Request(
            "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash-preview-tts:generateContent",
            data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
        with urllib.request.urlopen(req, timeout=180) as r:
            pcm = base64.b64decode(json.load(r)["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
        break
    except urllib.error.HTTPError as e:
        print("HTTP", e.code, e.read().decode()[:300])
        time.sleep(65)
else:
    raise SystemExit("voice request failed")
os.makedirs("voice_lines", exist_ok=True)
with wave.open("voice_lines/dialogue.wav", "wb") as f:
    f.setnchannels(1)
    f.setsampwidth(2)
    f.setframerate(24000)
    f.writeframes(pcm)
print("OK dialogue", round(len(pcm) / 48000, 1), "s")
