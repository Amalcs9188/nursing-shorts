"""Picks an emoji icon for a point from its words (a script can also set "emoji" itself)."""
import re

RULES = [
    (r"antidote|overdose|toxicit|poison", "🧪"),
    (r"ecg|ekg|rhythm|arrhythm", "📈"),
    (r"pregnan|labou?r|obstet|placenta|uterus|pre-eclampsia|eclampsia", "🤰"),
    (r"insulin|diabet|glucose|sugar", "🍬"),
    (r"burn", "🔥"),
    (r"waste|\bbins?\b|disposal", "🗑️"),
    (r"hand hygiene|hand wash|hand rub", "🧼"),
    (r"exam|ncle|norcet|mnemonic|trick|remember", "🧠"),
    (r"heart|cardiac|pulse|tetralogy|fallot|carditis", "🫀"),
    (r"blood|haemat|hemat|anaemi|anemi|iron|bleed", "🩸"),
    (r"breath|respir|lung|cough|croup|airway|oxygen|pneumonia|stridor", "🫁"),
    (r"brain|seizure|fit|neuro|hydroceph|fontanelle|chorea|head", "🧠"),
    (r"eye|vision|blind|bitot|conjunctiv|sunset", "👁️"),
    (r"bone|rickets|hip|foot|club|ortolani|barlow|joint|ponseti|cast|tenotomy|brace|harness", "🦴"),
    (r"vaccin|immunis|immuniz|inject|intradermal|ppd|mantoux|dose", "💉"),
    (r"steroid|drug|medic|zinc|vitamin|tablet|antibiotic|iv fluid|i v", "💊"),
    (r"biopsy|test|diagnos|culture|x-ray|scan|measure|induration", "🔬"),
    (r"surgery|surgical|repair|pyloromyotomy|shunt|operation", "🏥"),
    (r"fever|febrile|temperature", "🤒"),
    (r"warm|heat|hypothermia|cold|conduction|convection|radiation|evaporation", "🌡️"),
    (r"virus|viral|infection|bacteria|strep|measles|tb|tubercul|enterocolitis|koplik", "🦠"),
    (r"breastfe|breast|feed|milk|nipple|latch", "🍼"),
    (r"food|calorie|protein|nutrition|eat|mango|carrot|veg", "🥦"),
    (r"vomit|stomach|bowel|colon|stool|meconium|abdomen|abdominal|intussus|pyloric", "🤢"),
    (r"fluid|ors|dehydrat|water|drink|thirst|urine|oedema|edema", "💧"),
    (r"kidney|renal|nephr|wilms", "🫘"),
    (r"skin|rash|colour|color|pale|pallor|jaundice|yellow|flaky", "🖐️"),
    (r"hour|minute|month|week|day|year|time|age", "⏱️"),
    (r"never|do not|don't|warning|danger|severe|emergency|watch|risk|red flag", "⚠️"),
    (r"walk|stand|sit|roll|motor|milestone|grasp|hand|block", "🧸"),
    (r"mother|kangaroo|skin-to-skin|parent", "🤱"),
    (r"score|point|criteria|number|mm|kg|ml", "🔢"),
    (r"baby|newborn|infant|neonat|child|toddler", "👶"),
]


def pick(*texts, default="🩺"):
    s = " ".join(t for t in texts if t).lower()
    s = re.sub(r"\*", "", s)
    for pat, e in RULES:
        if re.search(pat, s):
            return e
    return default
