"""Writes a brand-new topic script with AI when the topic bank runs out.

Uses Google Gemini if GEMINI_API_KEY is set (free tier at https://aistudio.google.com/apikey),
otherwise Claude if the `anthropic` package and a sign-in / ANTHROPIC_API_KEY are available.
Without either it returns None and nursing_main.py logs that no topics are left.
"""
import glob
import json
import os
import re
import time

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")
CLAUDE_MODEL = "claude-opus-5-5"

EXAMPLE = os.path.join(os.path.dirname(__file__), "example_script.json")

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
- VOICE: the narration ("say" fields) sounds like the viewer's best friend explaining it over tea, not a
  textbook. Warm, casual, simple English: "Okay, so...", "Here's the trick", "Trust me", "See? Not scary".
  Talk to the viewer as "you" and about "your patient". Contractions, short spoken sentences, little
  reactions ("Easy, right?", "Remember that!"). Never robotic lists like "X is Y. Z is W."
- TEACH, DON'T LIST: the viewer must understand it, not just hear facts.
  * Start with what it is or why it matters, in plain words, before any numbers.
  * Explain every medical word the first time ("bicarbonate comes from the kidneys").
  * Give the "why" in a few words where it helps ("so the fluid flows in", "it stains the teeth").
  * If there are steps, say "Step one... Step two..." and never skip the first step a student needs.
  * Where it fits, add a worked example or a real patient case before the quiz ("Let's do one together").
  * At most 2-3 spoken numbers per point; extra numbers go only on screen.
- FLOW: the narration is read as ONE continuous talk, so it must sound like one person explaining one idea,
  not a list of separate facts. Each line follows from the one before, using small links like "So", "That's
  why", "Now", "But", "And here's the catch". When a new scene starts, one short bridge says why we move on
  ("Okay, you spotted it. Now what do you do?"). Never jump to a new subject without that bridge.
- Same JSON shape as the example. 2-3 scenes, 5-8 points in total. Each point "say" is 1-2 short spoken
  sentences (max ~18 words). No scene "say". The whole video must be 40-50 seconds.
- THE HOOK DECIDES THE VIDEO: most viewers swipe away in the first 1-2 seconds.
  * "hook" is the big text on the first frame (max 40 characters). "hook_say" is the first spoken line
    (max 14 words). Neither may start with "Nursing students", "Nursing exam tip" or "Today we".
  * Open with stakes or curiosity, a concrete picture, in the first 3-4 words: a patient in trouble
    ("Your patient's lips swell up after a new drug"), a dangerous mistake ("Inject in the wrong spot
    and you can hit the sciatic nerve"), a surprising fact ("Red skin that doesn't fade? Already an
    ulcer"), or a direct challenge ("Used needle. Which bin? Most people get this wrong.").
  * Must be true, and the video must pay it off. No clickbait, no fake urgency.
  * Do not say "Quiz at the end" (it is shown on screen).
- "text" is the on-screen card (max ~45 characters); wrap 1-3 key words in **double asterisks**.
- In "say", spell out abbreviations and units so a voice reads them well ("I V", "m l", "milli equivalents").
- Quiz: exactly 3 options labelled "A) ", "B) ", "C) ". "outro" is "Answer: <the correct option exactly>".
- Quiz "say" is the question, said like a friend ("Your turn. ..."; no "Quick quiz!" - it is on screen).
  outro_say says the answer with a quick reason or the memory trick, asks "Got it right? Comment below.",
  then ends with "Follow for more!"
- "title": catchy, max 60 characters. "topic": 1-2 words. description: 1-2 sentences. tags: 6-10 strings.
- Set "id" to "new" and "priority" to 10.
- Where it helps, give a scene a "diagram" (it is drawn on screen; item i lights up with point i,
  so use one item per point, in the same order, with the same values as the point text):
    {{"type": "ranges", "items": [{{"label": "Sodium", "low": 135, "high": 145, "min": 120, "max": 160, "unit": "mEq/L"}}]}}
        for normal values (min/max = the ends of the bar; "text" may replace the printed value)
    {{"type": "table", "items": [{{"left": "Plan A", "right": "No dehydration: home care", "color": "yellow"}}]}}
        for steps, comparisons, numbers, mnemonics (left max ~14 characters, right max ~30; "color" optional)
    {{"type": "angles", "items": [{{"label": "IM", "deg": 90, "text": "90°", "layer": "intramuscular"}}]}}
        for needle angles (layer: intradermal, subcutaneous, intramuscular or intravenous)
    {{"type": "body", "items": [{{"part": "head", "value": "9%"}}]}}
        for body regions (part: head, arms, legs, trunk_front, trunk_back, perineum)
  Leave it out when no diagram fits. Never invent values that are not in the points.
- Instead of a diagram, a point (or a scene) may have an "anim":
    {{"type": "ecg", "variant": "normal|high_k|low_k|brady|tachy", "hr": 72, "label": "short text"}}
    {{"type": "iv", "text": "10 mEq/hr", "bag": "KCl"}}   or   {{"type": "cpr", "rate": 110, "depth": "5–6 cm"}}
    {{"type": "lungs", "rate": 16, "label": "12–20 breaths/min"}}
    {{"type": "thermometer", "value": 39.0, "lo": 34, "hi": 42, "normal": [36.5, 37.5], "label": "High fever"}}
    {{"type": "gauge", "value": 150, "text": "150/95", "label": "Hypertension"}}   (blood pressure dial)
    {{"type": "glucometer", "value": 62, "label": "Below 70 = hypoglycemia"}}
    {{"type": "oximeter", "spo2": 98, "hr": 80}}
  Use them only when the point is really about that thing, and only with correct values.

Example:
{example}

Reply with only the JSON object."""


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# both video series share one topic memory: the 12 PM 3D video and the 6 PM video never repeat each other
ALL_SCRIPT_DIRS = [os.path.join(ROOT, "nursing", "scripts"), os.path.join(ROOT, "nursing3d", "scripts")]


def _used_titles(scripts_dir):
    titles = []
    for d in dict.fromkeys([os.path.abspath(scripts_dir)] + ALL_SCRIPT_DIRS):
        for p in sorted(glob.glob(os.path.join(d, "*.json"))):
            with open(p, encoding="utf-8") as f:
                titles.append(json.load(f)["title"])
    return titles


EXTRA_3D = """
This script is for the 3D series: a friendly 3D nurse talks straight to the camera. Do NOT use "anim".
Prefer a "table" diagram (or "ranges") in at least one scene, since it is shown next to the nurse.
Pick a topic that is clearly different from every title in the list above (not just reworded)."""


# newest free model first; if it is busy (503) or over quota, fall back to the next one
MODEL_CANDIDATES = [GEMINI_MODEL, "gemini-3.8-flash", "gemini-3.7-flash", "gemini-3.6-flash",
                    "gemini-3.5-flash", "gemini-2.5-flash"]


def gemini_clients():
    """Yields (service, client). AI Studio first; AQ.... keys may also be Vertex AI express keys."""
    from google import genai
    key = os.environ["GEMINI_API_KEY"].strip().strip("\"'")
    yield "AI Studio", genai.Client(api_key=key)
    if key.startswith("AQ."):
        yield "Vertex AI", genai.Client(vertexai=True, api_key=key)


LAST_MODEL = None


def _ask_gemini(prompt):
    global LAST_MODEL
    from google.genai import types
    last = None
    for rnd in range(3):                                    # 3 rounds, waiting between them if all are busy
        for _, client in gemini_clients():
            for model in dict.fromkeys(MODEL_CANDIDATES):
                try:
                    resp = client.models.generate_content(
                        model=model, contents=prompt,
                        config=types.GenerateContentConfig(response_mime_type="application/json",
                                                           temperature=0.8))
                    LAST_MODEL = model
                    return resp.text
                except Exception as e:
                    last = e
        time.sleep(30 * (rnd + 1))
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


REVIEW = """You are a senior nursing educator checking a YouTube Shorts script before it is published.
Check every fact (numbers, drug doses, normal values, signs, nursing actions) against standard nursing
textbooks and current guidelines. Fix anything wrong, unsafe or misleading, and make sure the quiz answer
is correct and matches "outro". If a scene has a "diagram", its values must match the points and
be correct. Keep the same JSON shape, the same topic, and the same style/length rules.
Reply with only the corrected JSON object.

Script:
{script}"""


def _clean_diagrams(script):
    """Drops any diagram that cannot be drawn, so a bad one never breaks a video."""
    try:
        from . import anim, diagrams
    except ImportError:
        import anim
        import diagrams
    for sc in script.get("scenes", []):
        if "diagram" in sc and not diagrams.valid(sc["diagram"]):
            print("generate: dropped a diagram that could not be drawn")
            sc.pop("diagram")
        for obj in [sc] + sc.get("points", []):
            if "anim" in obj and not anim.valid(obj["anim"]):
                print("generate: dropped an animation that could not be drawn")
                obj.pop("anim")


def _parse(text):
    m = re.search(r"\{.*\}", text or "", re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def new_script(scripts_dir, id_prefix="", extra=""):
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
    prompt = PROMPT.format(used="; ".join(used), example=example).replace(
        "\n\nExample:", extra + "\n\nExample:", 1)
    n_here = len(glob.glob(os.path.join(scripts_dir, "*.json")))
    for attempt in range(3):
        try:
            text = ask(prompt)
        except Exception as e:                      # network, quota, bad key...
            print(f"generate ({name}): {type(e).__name__}: {e}")
            return None
        script = _parse(text)
        if not script or not _valid(script) or script["title"] in used:
            continue
        # second pass: fact-check and correct the script
        try:
            checked = _parse(ask(REVIEW.format(script=json.dumps(script, indent=2, ensure_ascii=False))))
            if checked and _valid(checked):
                script = checked
                print(f"generate ({name}): fact-check pass done")
        except Exception as e:
            print(f"generate ({name}): fact-check skipped - {type(e).__name__}")
        _clean_diagrams(script)
        script["priority"] = 10
        slug = re.sub(r"[^a-z0-9]+", "-", script["title"].lower()).strip("-")[:40].strip("-")
        script["id"] = f"{id_prefix}{n_here + 1:03}-{slug}"
        if extra:
            for sc in script.get("scenes", []):          # 3D series: no 2D-only animations
                for obj in [sc] + sc.get("points", []):
                    obj.pop("anim", None)
        script["generated_by"] = f"{name} {LAST_MODEL or ''}".strip()
        with open(os.path.join(scripts_dir, script["id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(script, f, indent=2, ensure_ascii=False)
        print(f"generate ({script['generated_by']}): wrote {script['id']}")
        return script
    print(f"generate ({name}): no valid script after 3 tries")
    return None
