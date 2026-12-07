# yt-auto

1. Install ffmpeg (`winget install ffmpeg`), then `pip install -r requirements.txt`.
2. In Google Cloud Console: enable YouTube Data API v3, create an API key, and create an
   OAuth "Desktop app" client. Save it as `client_secret.json` in this folder.
3. `$env:YT_API_KEY="your-key"`
4. `python main.py` makes a Short in `output/` for review.
   `python main.py --upload` also uploads it (private by default, see `PRIVACY` in config.py).

Schedule it with Windows Task Scheduler for full automation.
Unaudited API projects have their uploads forced to private until Google audits them.

---

# Nursing Shorts channel (original animated videos, daily upload)

Every day at 6 PM, Windows Task Scheduler ("Nursing Shorts Daily Upload") runs `run_daily.bat`.
It takes the next unused topic in `nursing/scripts/`, renders an animated 1080x1920 Short
(moving background, animated cards, word-by-word captions, AI voice-over, generated music and
sound effects) to `output/nursing/`, and uploads it to YouTube (Education category).

One-time setup (only you can do this):
1. https://console.cloud.google.com : create a project, enable **YouTube Data API v3**.
2. OAuth consent screen: External, add your Google account as a test user.
3. Credentials -> Create OAuth client ID -> **Desktop app** -> download JSON,
   save it here as `client_secret.json`.
4. `python nursing_main.py --login` : sign in with the Google account that owns the channel.
   This creates `token.pickle`; after that uploads run on their own.
5. To get uploads public automatically, apply for the free YouTube API audit
   (https://support.google.com/youtube/contact/yt_api_form). Until it's approved, YouTube
   makes API uploads private: publish them in YouTube Studio.

Commands:
- `python nursing_main.py --list` : topics and their status
- `python nursing_main.py` : render the next topic without uploading (to preview)
- `python nursing_main.py --id 005-ors-plans-a-b-and-c` : render one topic
- `python nursing_main.py --upload` : what the daily task runs

Settings (voice, speed, channel name, colours) are in `NURSING` in `config.py`.
Logs: `nursing_log.txt`. Progress: `nursing_done.json`.

New topics: add a JSON file to `nursing/scripts/` (copy an existing one). When the bank
runs out, `nursing/generate.py` can write new scripts with Claude automatically:
`pip install anthropic`, then `ant auth login` (or set ANTHROPIC_API_KEY). About a few cents
per script. Check generated scripts for accuracy.

## Runs on GitHub Actions (laptop can stay off)
Repo: https://github.com/Amalcs9188/nursing-shorts (private).
`.github/workflows/daily-short.yml` runs daily at 3 PM IST on a Windows runner: it renders the next
topic, uploads it scheduled for 6 PM IST two days ahead, and commits `nursing_done.json` back.
Manual run: Actions -> Daily nursing Short -> Run workflow (mode `preview` = render only, no upload).
Secrets: `YT_TOKEN_B64` (base64 of token.pickle), `YT_CLIENT_SECRET_JSON`, optional `GEMINI_API_KEY`.
If YouTube login expires: run `python nursing_main.py --login` here, then
`base64 -w0 token.pickle | gh secret set YT_TOKEN_B64`.
The laptop task "Nursing Shorts Daily Upload" is disabled so videos aren't uploaded twice.
Gemini writes new topics only after all topic files have been uploaded.
