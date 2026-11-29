# Better Day by Day — auto motivational videos

Uploads one Spanish motivational video, **13–15 minutes long**, every 48 hours to **@betterdaybyday0**. It runs on GitHub Actions and uses only free services.

| Step | Free tool |
|---|---|
| Topic research | YouTube Data API v3. It reads only the titles of the latest uploads from the reference channel **@MenteInteligente-t8l**. |
| Script + human-style rewrite | Groq free tier (`openai/gpt-oss-120b`), plus Google Gemini if you add a key |
| Voice | `edge-tts` (Microsoft neural voices, `es-MX-JorgeNeural` by default) |
| Footage | Pexels API, with Pixabay as the fallback |
| Stickers | Noto Emoji, including the flags of Spanish-speaking countries |
| Fonts | Cinzel, EB Garamond, IM Fell (Google Fonts) |
| Render | Pillow + ffmpeg |
| Upload | YouTube Data API v3 (resumable upload + custom thumbnail) |

## What a video looks like
Each video is laid out as an **open old book** with a leather cover, aged parchment pages and gold tooling.
- **Left page:** a *chapter card* with a wax seal that summarises the current part of the script, for example "CAPÍTULO II — LO QUE NO DEBES HACER". The card stays up for the whole section and changes when the topic changes.
- **Left page, bottom:** a **sticker** that matches what is being said. A new sticker replaces the old one every 10 seconds, so one is always visible. Flags appear when the narrator greets México, España, Argentina and other countries.
- **Right page:** the stock footage, shown as a framed *illustration plate* with a warm sepia look. The subtitles are written below it in ink.

## Setup (one time, about 20 minutes)

### 1. Free API keys
- **Groq:** https://console.groq.com/keys → `GROQ_API_KEY`
- **Gemini** (optional): https://aistudio.google.com/apikey → `GEMINI_API_KEY`. You need at least one of Groq or Gemini.
- **Pexels:** https://www.pexels.com/api/ → `PEXELS_API_KEY`
- **Pixabay** (optional): https://pixabay.com/api/docs/ → `PIXABAY_API_KEY`

### 2. YouTube API access
1. Go to https://console.cloud.google.com, create a project and enable **YouTube Data API v3**.
2. Under **OAuth consent screen**, choose External and add your Google account as a **Test user**. Then click **Publish app** ("In production"). If the app stays in Testing, the refresh token expires after 7 days.
3. Under **Credentials**, choose Create OAuth client ID → **Desktop app** → download the JSON file as `scripts/client_secret.json`.
4. Run this on your PC:
   ```
   pip install -r requirements.txt
   python scripts/get_refresh_token.py
   ```
   Log in and choose the **Better Day by Day** channel. The script prints `YT_CLIENT_ID`, `YT_CLIENT_SECRET` and `YT_REFRESH_TOKEN`.
5. Verify your channel at https://www.youtube.com/verify. Custom thumbnails don't work without this.

### 3. GitHub
1. Create a **private** repo and push this folder to it. `.gitignore` already keeps `client_secret.json` out.
2. In the repo, go to Settings → Secrets and variables → Actions → **New repository secret** and add:
   `GROQ_API_KEY`, `PEXELS_API_KEY`, `PIXABAY_API_KEY`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`
   (plus `GEMINI_API_KEY` if you have one).
3. Optional **Variables** in the same place: `YT_PRIVACY` (public/unlisted/private), `TTS_VOICE` (e.g. `es-ES-AlvaroNeural`), `VIDEO_MIN_MINUTES` / `VIDEO_MAX_MINUTES` (default 13 / 15).
4. Go to Actions → *Auto motivational video* → **Run workflow**. For your first test, tick **no_upload**, then download the MP4 from the run's artifacts.

The workflow checks every day at 15:00 UTC. It builds and uploads only when 47 hours or more have passed since the last upload, which gives one video every 2 days. Each upload is logged in `data/history.json`, and the bot commits that file back to the repo. The log prevents repeated topics and also keeps the scheduled workflow from being auto-disabled for inactivity.

## Run locally
Put your keys in a `.env` file in the project root, one `KEY=value` per line. It is gitignored and loaded automatically.
```
python src/main.py --demo        # offline test, uses data/demo_script.json
python src/main.py --no-upload   # full pipeline with your keys, no upload
```
The output is in `build/video.mp4` and `build/thumbnail.jpg`.

## How the 13–15 minute length is guaranteed
1. The AI drafts the script, then rewrites it **one section at a time** to a fixed word budget. This pass also makes it sound human.
2. After the voice is generated, the real length is measured. If it falls outside 13–15 minutes, the script is resized using this voice's measured speed, and the voice is made again (up to two times).
3. If it is still slightly off, the speaking speed is nudged by a few percent. If nothing works, the run fails instead of uploading a video of the wrong length.

## Important notes
- **New API projects upload as PRIVATE.** Google locks videos uploaded through an unaudited API project to private. To publish automatically as public, submit the free audit form: https://support.google.com/youtube/contact/yt_api_form. Until the audit is approved, change each video to Public in YouTube Studio.
- **The scripts are original.** The reference channel only supplies topic inspiration (its titles). The bot doesn't download or rewrite that channel's transcripts. Re-voiced copies of another creator's videos count as "reused content" on YouTube: they can't be monetized and can get copyright strikes.
- Background music is optional. Put CC0 or royalty-free `.mp3` files in `assets/music/`.
