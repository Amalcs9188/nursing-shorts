"""Optional: write a brand-new topic script with Claude when the topic bank runs out.

Needs `pip install anthropic` plus a sign-in (`ant auth login`) or ANTHROPIC_API_KEY.
Without those it simply returns None and nursing_main.py logs that no topics are left.
Each new script costs a few US cents.
"""
import glob
import json
import os
import re

MODEL = "claude-opus-5-5"

EXAMPLE = os.path.join(os.path.dirname(__file__), "scripts", "001-apgar-score.json")

PROMPT = """You write scripts for a faceless YouTube Shorts channel that teaches nursing students
(BSc Nursing, GNM, NCLEX) in under 60 seconds. Write ONE new script on a high-yield exam topic
(child health, medical-surgical, community health, OBG, pharmacology, fundamentals, mental health).

Rules:
- Original wording, clinically accurate, follows current standard textbook guidance.
- NOT any of these topics already covered: {used}
- Same JSON shape as the example. 1-3 scenes, 6-8 points in total, each "say" one short spoken sentence.
- "text" is the on-screen card (max ~45 characters); wrap 1-3 key words in **double asterisks** to highlight.
- Spell out abbreviations in "say" so a text-to-speech voice reads them well (e.g. "I V", "O R S").
- Quiz: 3 options labelled "A) ", "B) ", "C) ". outro is "Answer: <option>".
- outro_say gives the answer, then ends with "Follow for a new nursing topic every day!"
- description: 1-2 sentences; tags: 6-10 strings.
- Leave "id" as "new".

Example:
{example}

Reply with only the JSON object."""


def new_script(scripts_dir):
    try:
        import anthropic
    except ImportError:
        return None
    paths = sorted(glob.glob(os.path.join(scripts_dir, "*.json")))
    used = []
    for p in paths:
        with open(p, encoding="utf-8") as f:
            used.append(json.load(f)["title"])
    with open(EXAMPLE, encoding="utf-8") as f:
        example = f.read()
    client = anthropic.Anthropic()
    try:
        resp = client.beta.messages.create(
            model=MODEL,
            max_tokens=16000,
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            output_config={"effort": "medium"},
            messages=[{"role": "user", "content": PROMPT.format(used="; ".join(used), example=example)}],
        )
    except anthropic.AuthenticationError:
        print("generate: not signed in to the Claude API (run `ant auth login` or set ANTHROPIC_API_KEY)")
        return None
    except anthropic.APIConnectionError:
        print("generate: no network")
        return None
    if resp.stop_reason != "end_turn":
        print("generate: stopped with", resp.stop_reason)
        return None
    text = "".join(b.text for b in resp.content if b.type == "text")
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    script = json.loads(m.group(0))
    for key in ("title", "scenes", "quiz", "outro_say"):
        if key not in script:
            print("generate: missing", key)
            return None
    slug = re.sub(r"[^a-z0-9]+", "-", script["title"].lower()).strip("-")[:40].strip("-")
    script["id"] = f"{len(paths) + 1:03}-{slug}"
    with open(os.path.join(scripts_dir, script["id"] + ".json"), "w", encoding="utf-8") as f:
        json.dump(script, f, indent=2, ensure_ascii=False)
    return script
