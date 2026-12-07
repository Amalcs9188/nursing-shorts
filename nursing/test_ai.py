"""End-to-end test: Gemini writes a new topic (in a temporary copy of the topic folder, so the real
topic list is untouched), then it is rendered to output/nursing/ai-test.mp4. Nothing is uploaded."""
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(HERE)
sys.path.insert(0, HERE)

import config                                    # noqa: E402
from nursing import generate, render             # noqa: E402

tmp = tempfile.mkdtemp()
scripts = os.path.join(tmp, "scripts")
shutil.copytree(os.path.join(HERE, "nursing", "scripts"), scripts)
script = generate.new_script(scripts)
if not script:
    sys.exit("AI TEST: FAILED - Gemini did not return a valid script")
print("AI TEST: script written by", script.get("generated_by"))
print(json.dumps(script, indent=2, ensure_ascii=False))
os.makedirs(config.NURSING_OUT, exist_ok=True)
out = os.path.join(config.NURSING_OUT, "ai-test.mp4")
dur = render.render(script, config.NURSING, out, os.path.join(tmp, "work"))
print(f"AI TEST: PASSED - rendered {out} ({dur:.1f}s)")
