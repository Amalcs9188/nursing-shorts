"""Writes a brand-new topic script with AI when the topic bank runs out.

Uses Google Gemini if GEMINI_API_KEY is set (free tier at https://aistudio.google.com/apikey),
otherwise Claude if the `anthropic` package and a sign-in / ANTHROPIC_API_KEY are available.
Without either it returns None and nursing_main.py logs that no topics are left.
"""
import glob
import json
import os
import re

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
CLAUDE_MODEL = "claude-opus-5-5"

EXAMPLE = os.path.join(os.path.dirname(__file__), "scripts", "033-abg-in-5-seconds-the-rome-trick.json")

PROMPT = """You write scripts for "Nursing in 60s", a faceless YouTube Shorts channel for nursing students
and nurses (BSc Nursing, GNM, NORCET / staff nurse exams, NCLEX). Write ONE new script.

Pick a topic that can go viral: something every nursing student or nurse needs and searches for
(medication safety, must-know numbers, memory tricks, "X vs Y" confusions, emergency care, procedures,
pharmacology, lab values, OBG, paediatrics, community health, infection control).
Make the hook create curiosity or urgency in the first 2 seconds (e.g. "This mistake can stop a heart",
"Screenshot this before your exam", "Most students get this wrong").

Do NOT repeat any of these topics already covered: {used}

Rules:
- Original wording. Clinically accurate and in line with standard nursing textbooks. No dangerous advice.
- Same JSON shape as the example. 1-3 scenes, 5-8 points in total. Each "say" is one short spoken sentence.
- "text" is the on-screen card (max ~45 characters); wrap 1-3 key words in **double asterisks**.
- In "say", spell out abbreviations and units so a voice reads them well ("I V", "m l", "milli equivalents").
- Quiz: exactly 3 options labelled "A) ", "B) ", "C) ". "outro" is "Answer: <the correct option exactly>".
- outro_say states the answer, then ends with "Follow for a new nursing topic every day!"
- "title": catchy, max 60 characters. "topic": 1-2 words. description: 1-2 sentences. tags: 6-10 strings.
- Set "id" to "new" and "priority" to 10.

Example:
{example}

Reply with only the JSON object."""


def _used_titles(scripts_dir):
    titles = []
    for p in sorted(glob.glob(os.path.join(scripts_dir, "*.json"))):
        with open(p, encoding="utf-8") as f:
            titles.append(json.load(f)["title"])
    return titles


MODEL_CANDIDATES = [GEMINI_MODEL, "gemini-flash-latest", "gemini-3-flash", "gemini-2.5-flash"]


def gemini_client():
    """AIza... keys = Google AI Studio; AQ.... keys = Vertex AI express mode."""
    from google import genai
    key = os.environ["GEMINI_API_KEY"].strip().strip("\"'")
    if key.startswith("AQ."):
        return genai.Client(vertexai=True, api_key=key)
    return genai.Client(api_key=key)


def _ask_gemini(prompt):
    from google.genai import types
    client = gemini_client()
    last = None
    for model in dict.fromkeys(MODEL_CANDIDATES):           # first model that exists for this key wins
        try:
            resp = client.models.generate_content(
                model=model, contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.9))
            return resp.text
        except Exception as e:
            last = e
            if "not found" not in str(e).lower() and "404" not in str(e):
                raise
    raise last


def _ask_claude(prompt):
    import anthropic
    client = anthropic.Anthropic()
    resp = client.beta.messages.create(
        model=CLAUDE_MODEL, max_tokens=16000, betas=["server-side-fallback-2026-07-01"],
        fallbacks="default", output_config={"effort": "medium"},
        messages=[{"role": "user", "content": prompt}])
    if resp.stop_reason != "end_turn":
        raise RuntimeError(f"Claude stopped with {resp.stop_reason}")
    return "".join(b.text for b in resp.content if b.type == "text")


def _valid(s):
    try:
        assert s["title"] and s["hook_say"] and s["outro_say"]
        assert 1 <= len(s["scenes"]) <= 3
        pts = [p for sc in s["scenes"] for p in sc["points"]]
        assert 3 <= len(pts) <= 9 and all(p["text"] and p["say"] for p in pts)
        q = s["quiz"]
        assert len(q["options"]) == 3 and q["question"] and q["say"]
        assert re.match(r"\s*Answer:\s*[ABC]\)", s["outro"])
        return True
    except (KeyError, TypeError, AssertionError):
        return False


def new_script(scripts_dir):
    if os.environ.get("GEMINI_API_KEY"):
        ask, name = _ask_gemini, "Gemini"
    else:
        try:
            import anthropic  # noqa: F401
        except ImportError:
            return None
        ask, name = _ask_claude, "Claude"
    with open(EXAMPLE, encoding="utf-8") as f:
        example = f.read()
    used = _used_titles(scripts_dir)
    prompt = PROMPT.format(used="; ".join(used), example=example)
    for attempt in range(3):
        try:
            text = ask(prompt)
        except Exception as e:                      # network, quota, bad key...
            print(f"generate ({name}): {type(e).__name__}: {e}")
            return None
        m = re.search(r"\{.*\}", text or "", re.S)
        if not m:
            continue
        try:
            script = json.loads(m.group(0))
        except json.JSONDecodeError:
            continue
        if not _valid(script) or script["title"] in used:
            continue
        script["priority"] = 10
        slug = re.sub(r"[^a-z0-9]+", "-", script["title"].lower()).strip("-")[:40].strip("-")
        script["id"] = f"{len(used) + 1:03}-{slug}"
        script["generated_by"] = name
        with open(os.path.join(scripts_dir, script["id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(script, f, indent=2, ensure_ascii=False)
        print(f"generate ({name}): wrote {script['id']}")
        return script
    print(f"generate ({name}): no valid script after 3 tries")
    return None
