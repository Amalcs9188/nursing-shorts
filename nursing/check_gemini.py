"""Checks that GEMINI_API_KEY works and which Gemini service/model answers. Never prints the key."""
import os
import sys

from generate import MODEL_CANDIDATES, gemini_clients

key = os.environ.get("GEMINI_API_KEY", "").strip().strip("\"'")
if not key:
    sys.exit("GEMINI CHECK: FAILED - the GEMINI_API_KEY secret is empty or not set")
print(f"GEMINI CHECK: key is set ({len(key)} characters, starts with {key[:3]!r})")
for service, client in gemini_clients():
    for model in dict.fromkeys(MODEL_CANDIDATES):
        try:
            resp = client.models.generate_content(model=model, contents="Reply with the single word OK.")
            print(f"GEMINI CHECK: {service} / {model} replied: {resp.text.strip()[:40]!r}")
            print(f"GEMINI CHECK: PASSED (topic writing will use {service} / {model})")
            sys.exit(0)
        except Exception as e:
            print(f"GEMINI CHECK: {service} / {model} failed - {type(e).__name__}: "
                  f"{str(e).replace(key, '***')[:220]}")
sys.exit("GEMINI CHECK: FAILED")
