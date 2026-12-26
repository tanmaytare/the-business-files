# The Business Files — Daily AI Reels Automation

A simple, maintainable cloud pipeline that generates **one 45–60 second Hinglish documentary-style vertical Reel (1080×1920)** every day at **9:00 AM IST**, even when your personal computer is switched off.

## What It Does
1. **Picks a unique business topic** (rotates across Indian Startups, Billionaire Stories, Business Success Stories, Company Secrets, Money & Finance, Business Rivalries & Mysteries) and avoids duplicates using `data/history.json`.
2. **Writes a fact-based Hinglish documentary script** using **Gemini API** (when `GEMINI_API_KEY` is set) or the built-in curated story bank.
3. **Generates a natural voiceover** via **ElevenLabs** (pre-configured for **Viraj** `FmBhnvP58BK0vz65OOj7` when `ELEVENLABS_API_KEY` is set) with exact word-level timestamps — automatically falling back to free `edge-tts` Indian neural voices if no key is set or quota runs out.
4. **Collects relevant visuals** in priority order: **Unsplash API** (`UNSPLASH_ACCESS_KEY`) → **Pixabay API** (`PIXABAY_API_KEY`) → **Pexels API** (if already owned) → **Openverse** (free, no key needed) → **Wikimedia Commons** → custom dark editorial documentary cards with gold stats.
5. **Renders the complete 9:16 MP4** with FFmpeg: smooth Ken Burns motion, crossfade transitions, top gold progress bar, kinetic word-highlighted animated subtitles, and subtle cinematic background music (custom MP3 from `assets/music/` or built-in copyright-free ambient score).
6. **Saves everything** (`reel.mp4`, `script.md`, `caption.txt`, `subtitles.ass`, `thumbnail.jpg`, `metadata.json`) and logs every publish attempt in `data/publish_log.csv`.
7. **Runs daily in the cloud** via GitHub Actions at `03:30 UTC` (**9:00 AM IST**), uploads every video to **GitHub Releases + Artifacts** for easy review, and opens a **GitHub Issue** (which emails you) if anything fails.

## Folder Structure
```text
the-business-files/
├── .github/workflows/daily-reel.yml   # Daily 9:00 AM IST cloud schedule
├── assets/music/                      # Optional: drop a royalty-free .mp3 here
├── data/
│   ├── history.json                   # Deduplication & episode records
│   └── publish_log.csv                # Success/failure log per platform
├── src/
│   ├── topics.py                      # Story picker & Gemini Hinglish writer
│   ├── voice.py                       # Neural TTS + word timing
│   ├── visuals.py                     # Pexels / Wikimedia / documentary cards
│   ├── music.py                       # Custom track or ambient score generator
│   ├── video.py                       # FFmpeg Ken Burns + ASS subtitles + mix
│   ├── publish.py                     # YouTube Shorts, IG Reels, FB Reels
│   └── storage.py                     # History, scripts, captions, CSV logger
├── config.py
├── run.py
└── requirements.txt
```

## Quick Local Test
```bash
pip install -r requirements.txt
python run.py --no-publish
```
Your generated video package will appear in `output/<date>_<slug>/`.

## Enabling Unlimited AI Stories, Voice & Visuals
Add these under **GitHub repo → Settings → Secrets and variables → Actions → Secrets**:
- `GEMINI_API_KEY` — Free key from https://aistudio.google.com/apikey (unlimited fresh daily fact-based Hinglish scripts).
- `ELEVENLABS_API_KEY` — From https://elevenlabs.io/app/settings/api-keys (uses voice **Viraj** `FmBhnvP58BK0vz65OOj7` by default; falls back to free `edge-tts` automatically).
- `UNSPLASH_ACCESS_KEY` — Free key from https://unsplash.com/oauth/applications (editorial stock photography).
- `PIXABAY_API_KEY` — Free instant key from https://pixabay.com/api/docs/ (since Pexels paused new API keys).
- `PEXELS_API_KEY` — Optional, only if you already have an existing Pexels key.

Optional **Repository Variables**:
- `ELEVENLABS_VOICE_ID` — default `FmBhnvP58BK0vz65OOj7` (Viraj)
- `ELEVENLABS_MODEL_ID` — default `eleven_multilingual_v2`
- `TTS_VOICE` — fallback edge-tts voice (default `en-IN-PrabhatNeural`; try `hi-IN-MadhurNeural`)
- `BRAND_NAME` — default `THE BUSINESS FILES`

## Enabling Automatic Publishing (Phase 2 — After Reviewing Videos)
By default, **`PUBLISH_ENABLED` is `false`**, so videos are only generated and saved to GitHub Releases for review.

Once you're happy with the quality:
1. Add the platform secrets in GitHub Secrets:
   - **YouTube Shorts**: `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`
   - **Instagram Reels & Facebook Reels**: `META_ACCESS_TOKEN`, `INSTAGRAM_ACCOUNT_ID`, `FACEBOOK_PAGE_ID`
   - **Optional Telegram Alerts**: `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`
2. Set Repository Variable **`PUBLISH_ENABLED`** to `true`.

> **Note for Instagram/Facebook:** Meta Graph API downloads the Reel from a public HTTPS URL (`PUBLIC_VIDEO_URL`). When this repo is **public**, the GitHub Release asset URL works automatically. If you keep the repo **private**, host `reel.mp4` on a public bucket/URL (e.g., Cloudflare R2 or S3) and pass it as `PUBLIC_VIDEO_URL`.

## Review & Failure Alerts
- **Review videos:** Open the **Releases** tab on GitHub to watch/download each day's `reel.mp4`, thumbnail, script, and caption from your phone or browser.
- **Duplicate protection:** Every episode slug is committed back to `data/history.json` after each run.
- **Failure alerts:** If a run fails, GitHub automatically opens an Issue (and notifies you via email + optional Telegram message).
