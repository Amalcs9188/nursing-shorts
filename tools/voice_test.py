"""Tries Gemini text-to-speech voices on a Malayalam line and saves each as an mp3 in voice_test/.
Run on GitHub (Actions > Voice test), where the Gemini key is stored."""
import os
import subprocess
import wave

from google import genai
from google.genai import types

TEXT = ("ഒരാൾ നിങ്ങളുടെ മുന്നിൽ കുഴഞ്ഞുവീഴുന്നു. CPR നമ്പറുകൾ നിങ്ങൾക്ക് അറിയാമോ? "
        "ഓക്കെ, മുതിർന്നവരിൽ CPR. നെഞ്ചിൽ മുപ്പത് തവണ അമർത്തുക, പിന്നെ രണ്ട് ശ്വാസം. മുപ്പതിന് രണ്ട്. "
        "വേഗത്തിൽ അമർത്തണം. ഒരു മിനിറ്റിൽ നൂറ് മുതൽ നൂറ്റിയിരുപത് വരെ. "
        "പിന്നെ നെഞ്ച് മുഴുവനായി തിരികെ ഉയരാൻ വിടുക. അപ്പോഴാണ് ഹൃദയത്തിൽ വീണ്ടും രക്തം നിറയുന്നത്.")
STYLE = ("Read this in natural, fluent Malayalam, like a friendly senior nurse explaining to a student: "
         "warm, clear, at a lively pace. Say CPR as C P R.\n\n")
MODELS = ["gemini-3.5-flash-tts", "gemini-2.5-flash-tts", "gemini-2.5-flash-preview-tts", "gemini-2.5-pro-tts",
          "gemini-2.5-flash-lite-preview-tts"]
VOICES = ["Kore", "Aoede", "Leda", "Puck", "Charon", "Orus"]
OUT = "voice_test"


def main():
    os.makedirs(OUT, exist_ok=True)
    key = (os.environ.get("GEMINI_TTS_KEY") or os.environ["GEMINI_API_KEY"]).strip().strip("\"'")
    print("key type:", "AQ (Vertex express)" if key.startswith("AQ.") else "AI Studio")
    clients = [("AI Studio", genai.Client(api_key=key)), ("Vertex", genai.Client(vertexai=True, api_key=key))]
    model = None
    for voice in VOICES:
        for name, client, m in ([model] if model else [(n, c, m) for n, c in clients for m in MODELS]):
            try:
                r = client.models.generate_content(
                    model=m, contents=STYLE + TEXT,
                    config=types.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types.SpeechConfig(voice_config=types.VoiceConfig(
                            prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=voice)))))
                pcm = r.candidates[0].content.parts[0].inline_data.data
            except Exception as e:
                print(f"{name} {m} / {voice}: {type(e).__name__} {str(e)[:220]}")
                continue
            model = (name, client, m)
            wav = os.path.join(OUT, f"{voice}.wav")
            with wave.open(wav, "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(24000)
                f.writeframes(pcm)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", wav, "-b:a", "128k",
                            os.path.join(OUT, f"Gemini-{voice}.mp3")], check=True)
            os.remove(wav)
            print(f"OK {name} {m} / {voice}: {len(pcm) / 48000:.1f}s")
            break


if __name__ == "__main__":
    main()
