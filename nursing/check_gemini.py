"""Checks that GEMINI_API_KEY works and which Gemini model answers. Never prints the key."""
import os
import sys

from generate import MODEL_CANDIDATES, gemini_client

key = os.environ.get("GEMINI_API_KEY", "").strip().strip("\"'")
if not key:
    sys.exit("GEMINI CHECK: FAILED - the GEMINI_API_KEY secret is empty or not set")
kind = "Vertex AI express key" if key.startswith("AQ.") else "AI Studio key" if key.startswith("AIza") else "unknown key type"
print(f"GEMINI CHECK: key is set ({len(key)} characters, {kind})")
client = gemini_client()
ok = None
for model in dict.fromkeys(MODEL_CANDIDATES):
    try:
        resp = client.models.generate_content(model=model, contents="Reply with the single word OK.")
        print(f"GEMINI CHECK: model {model} replied: {resp.text.strip()[:40]!r}")
        ok = model
        break
    except Exception as e:
        print(f"GEMINI CHECK: model {model} failed - {type(e).__name__}: {str(e).replace(key, '***')[:300]}")
if not ok:
    sys.exit("GEMINI CHECK: FAILED")
print(f"GEMINI CHECK: PASSED (topic writing will use {ok})")
