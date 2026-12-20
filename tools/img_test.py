"""Tries Gemini image generation for cartoon backgrounds -> bg_test/*.png. Manual test; uploads nothing."""
import base64
import json
import os
import time
import urllib.error
import urllib.request

STYLE = ("Flat 2D cartoon background for an animated YouTube Short, vertical 9:16, bright warm colours, clean "
         "outlines, soft shading, in the style of a modern TV cartoon. Empty scene: no people, no animals, no text, "
         "no signs with letters, no logos. Leave open floor space in the lower half for characters to stand. Scene: ")
SCENES = {
    "town_teashop": "a small town street in Kerala, India with a roadside tea shop (chaya kada) with a wooden bench, "
                    "glass jars of snacks, coconut trees, tiled roofs, a parked auto rickshaw, morning light",
    "home_kitchen": "a traditional Kerala home kitchen with a dining table, steel plates and tumblers, a clay pot, "
                    "a window with coconut trees outside, warm afternoon light",
    "bus_stop_rain": "a Kerala bus stop shelter in the monsoon rain, wet road, green paddy fields behind, "
                     "an old blue bus far in the distance, grey sky",
}
MODELS = ["gemini-2.5-flash-image", "gemini-2.5-flash-image-preview", "gemini-3-pro-image-preview",
          "gemini-2.0-flash-preview-image-generation"]


def gen(key, model, prompt):
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["TEXT", "IMAGE"]}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=180) as r:
        data = json.load(r)
    for p in data["candidates"][0]["content"]["parts"]:
        if "inlineData" in p:
            return base64.b64decode(p["inlineData"]["data"])
    raise RuntimeError("no image in reply")


key = (os.environ.get("GEMINI_TTS_KEY") or os.environ["GEMINI_API_KEY"]).strip().strip("\"'")
os.makedirs("bg_test", exist_ok=True)
model = None
for name, scene in SCENES.items():
    for m in ([model] if model else MODELS):
        try:
            png = gen(key, m, STYLE + scene)
        except urllib.error.HTTPError as e:
            print(m, name, "HTTP", e.code, e.read().decode()[:220])
            if e.code == 429:
                time.sleep(40)
            continue
        except Exception as e:
            print(m, name, type(e).__name__, str(e)[:200])
            continue
        model = m
        open(f"bg_test/{name}.png", "wb").write(png)
        print("OK", m, name, len(png) // 1024, "KB")
        break
