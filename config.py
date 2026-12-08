import os

API_KEY = os.environ.get("YT_API_KEY", "")      # YouTube Data API v3 key
CLIENT_SECRETS = "client_secret.json"            # OAuth client (Desktop app) for uploads

REGION = "US"
# "creative_commons" = only CC-licensed popular videos (safe to reuse with credit)
# "trending"         = YouTube's most-popular chart (copyright risk: strikes/demonetization)
SOURCE_MODE = "creative_commons"
CATEGORY_ID = None        # e.g. "20" gaming, "24" entertainment, None = all
MAX_CANDIDATES = 10

CLIP_SECONDS = 40         # Shorts must be under 60s
REFRAME = "blur"          # "blur" = whole frame over blurred background, "crop" = center crop to 9:16
BURN_CAPTIONS = True      # word-by-word highlighted captions
PRIVACY = "private"       # private | unlisted | public  (review first, then publish)
CLIPS_PER_RUN = 1
OUT_DIR = "output"

# ---------------------------------------------------------------- nursing Shorts channel
NURSING = {
    "voice": "en-US-AndrewMultilingualNeural",   # free Microsoft Edge neural voice
    "rate": "+15%",
    "channel": "Nursing in 60s",          # <- change to your channel name
    "badge": "NURSING EXAM TIP",
    "theme": "paper",                     # paper (cut-out collage + nurse) | dark
    "palette": [(10, 30, 70), (20, 70, 120), (60, 30, 110)],
    "music_dir": "nursing/music",         # put YouTube Audio Library tracks here
}
NURSING_OUT = "output/nursing"
NURSING_PRIVACY = "public"   # unaudited API projects are forced to private by YouTube anyway
NURSING_CATEGORY = "27"      # Education
NURSING_PUBLISH_TIME = "18:00"   # videos go public at this local time (6 PM IST = after college hours)
NURSING_SCHEDULE_AHEAD = int(os.environ.get("SCHEDULE_AHEAD") or 2)   # days of videos kept uploaded ahead
NURSING_HASHTAGS = ["#nursing", "#nursingstudent", "#nursingschool", "#nurse", "#nclex",
                    "#bscnursing", "#nursingexam", "#medical", "#shorts"]
