"""Lists the Gemini models this key can use and tests the strongest ones. Never prints the key."""
import os
from google import genai

key = os.environ["GEMINI_API_KEY"].strip().strip("\"'")
c = genai.Client(api_key=key)
names = sorted(m.name.replace("models/", "") for m in c.models.list()
               if "generateContent" in (getattr(m, "supported_actions", None) or ["generateContent"]))
print("GEMINI MODELS:", ", ".join(n for n in names if n.startswith("gemini")))
for n in ["gemini-4-argon", "gemini-4-carbon", "gemini-4-hydrogen", "gemini-4-neon", "gemini-3.8-flash", "gemini-3.7-flash"]:
    try:
        r = c.models.generate_content(model=n, contents="Reply with the single word OK.")
        print(f"GEMINI TEST: {n} OK -> {r.text.strip()[:20]!r}")
    except Exception as e:
        print(f"GEMINI TEST: {n} FAILED - {type(e).__name__}: {str(e).replace(key, '***')[:160]}")
