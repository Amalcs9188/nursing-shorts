"""Checks that GEMINI_API_KEY works and that the model used for topic writing exists. Never prints the key."""
import os
import sys

from google import genai

from generate import GEMINI_MODEL

key = os.environ.get("GEMINI_API_KEY", "").strip().strip("\"'")
if not key:
    sys.exit("GEMINI CHECK: FAILED - the GEMINI_API_KEY secret is empty or not set")
print(f"GEMINI CHECK: key is set ({len(key)} characters)")
client = genai.Client(api_key=key)
try:
    names = [m.name for m in client.models.list()]
    flash = [n for n in names if "flash" in n]
    print(f"GEMINI CHECK: key accepted, {len(names)} models available, e.g. {', '.join(flash[:6])}")
    resp = client.models.generate_content(model=GEMINI_MODEL, contents="Reply with the single word OK.")
    print(f"GEMINI CHECK: model {GEMINI_MODEL} replied: {resp.text.strip()[:40]!r}")
    print("GEMINI CHECK: PASSED")
except Exception as e:
    msg = str(e).replace(key, "***")
    sys.exit(f"GEMINI CHECK: FAILED - {type(e).__name__}: {msg[:400]}")
