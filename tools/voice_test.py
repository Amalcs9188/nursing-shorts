"""Tries Gemini text-to-speech voices on a Malayalam line and saves each as an mp3 in voice_test/.
Run on GitHub (Actions > Voice test), where the Gemini key is stored. Never prints the key."""
import base64
import json
import os
import subprocess
import urllib.error
import urllib.request
import wave

TEXT = ("ഒരാൾ നിങ്ങളുടെ മുന്നിൽ കുഴഞ്ഞുവീഴുന്നു. CPR നമ്പറുകൾ നിങ്ങൾക്ക് അറിയാമോ? "
        "ഓക്കെ, മുതിർന്നവരിൽ CPR. നെഞ്ചിൽ മുപ്പത് തവണ അമർത്തുക, പിന്നെ രണ്ട് ശ്വാസം. മുപ്പതിന് രണ്ട്. "
        "വേഗത്തിൽ അമർത്തണം. ഒരു മിനിറ്റിൽ നൂറ് മുതൽ നൂറ്റിയിരുപത് വരെ. "
        "പിന്നെ നെഞ്ച് മുഴുവനായി തിരികെ ഉയരാൻ വിടുക. അപ്പോഴാണ് ഹൃദയത്തിൽ വീണ്ടും രക്തം നിറയുന്നത്.")
STYLE = ("Read this in natural, fluent Malayalam, like a friendly person explaining to a friend: "
         "warm, clear, at a lively pace. Say CPR as C P R.\n\n")
MODELS = ["gemini-3.5-flash-tts", "gemini-2.5-flash-preview-tts", "gemini-2.5-flash-tts", "gemini-2.5-pro-preview-tts"]
VOICES = ["Kore", "Aoede", "Leda", "Puck", "Charon", "Orus"]
OUT = "voice_test"


def call(key, version, model, voice):
    body = {"contents": [{"parts": [{"text": STYLE + TEXT}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/{version}/models/{model}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.load(r)
    return base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])


def main():
    os.makedirs(OUT, exist_ok=True)
    key = (os.environ.get("GEMINI_TTS_KEY") or os.environ["GEMINI_API_KEY"]).strip().strip("\"'")
    print("using", "GEMINI_TTS_KEY" if os.environ.get("GEMINI_TTS_KEY") else "GEMINI_API_KEY")
    found = None
    for voice in VOICES:
        for version, model in ([found] if found else [(v, m) for v in ("v1beta", "v1alpha") for m in MODELS]):
            try:
                pcm = call(key, version, model, voice)
            except urllib.error.HTTPError as e:
                print(f"{version} {model} / {voice}: HTTP {e.code} {e.read().decode()[:200]}")
                continue
            except Exception as e:
                print(f"{version} {model} / {voice}: {type(e).__name__} {str(e)[:200]}")
                continue
            found = (version, model)
            wav = os.path.join(OUT, f"{voice}.wav")
            with wave.open(wav, "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(24000)
                f.writeframes(pcm)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-b:a", "128k",
                            os.path.join(OUT, f"Gemini-{voice}.mp3")], check=True)
            os.remove(wav)
            print(f"OK {version} {model} / {voice}: {len(pcm) / 48000:.1f}s")
            break


if __name__ == "__main__":
    main()


def call_styled(key, voice, prompt, model="gemini-2.5-flash-preview-tts"):
    body = {"contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
        data=json.dumps(body).encode(), headers={"Content-Type": "application/json", "x-goog-api-key": key})
    with urllib.request.urlopen(req, timeout=120) as r:
        data = json.load(r)
    return base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
