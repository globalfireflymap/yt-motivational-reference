"""Central configuration. Everything can be overridden with environment variables
(GitHub Actions secrets / variables)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
ASSETS_DIR = ROOT / "assets"
CACHE_DIR = ROOT / ".cache"
BUILD_DIR = ROOT / "build"

# Load a local .env (KEY=value lines) for runs on your PC. Real env vars win.
_env_file = ROOT / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip().strip('"').strip("'"))

for d in (DATA_DIR, CACHE_DIR, BUILD_DIR):
    d.mkdir(parents=True, exist_ok=True)


def env(name, default=None):
    v = os.environ.get(name)
    return v if v not in (None, "") else default


# ---- channels --------------------------------------------------------------
REFERENCE_CHANNEL_HANDLE = env("REFERENCE_CHANNEL_HANDLE", "@MenteInteligente-t8l")
LANGUAGE = env("VIDEO_LANGUAGE", "es")

# ---- schedule --------------------------------------------------------------
MIN_HOURS_BETWEEN_UPLOADS = float(env("MIN_HOURS_BETWEEN_UPLOADS", "47"))  # ~48h, minus cron jitter

# ---- free AI (script writer) ----------------------------------------------
GEMINI_API_KEY = env("GEMINI_API_KEY")
GEMINI_MODEL = env("GEMINI_MODEL", "gemini-2.5-flash")
GROQ_API_KEY = env("GROQ_API_KEY")
GROQ_MODEL = env("GROQ_MODEL", "openai/gpt-oss-120b")
# Every video must land between these lengths (minutes). The writer aims for the middle,
# then main.py measures the real narration and resizes the script if it is outside.
VIDEO_MIN_MINUTES = float(env("VIDEO_MIN_MINUTES", "13"))
VIDEO_MAX_MINUTES = float(env("VIDEO_MAX_MINUTES", "15"))
WORDS_PER_MINUTE = float(env("WORDS_PER_MINUTE", "140"))  # first guess; corrected from the real TTS
TARGET_WORDS = int(env("TARGET_WORDS", str(int((VIDEO_MIN_MINUTES + VIDEO_MAX_MINUTES) / 2 * WORDS_PER_MINUTE))))

# ---- free TTS (Microsoft Edge neural voices via edge-tts) ------------------
TTS_VOICE = env("TTS_VOICE", "es-MX-JorgeNeural")
TTS_RATE = env("TTS_RATE", "-6%")
TTS_PITCH = env("TTS_PITCH", "-2Hz")

# ---- free stock footage ----------------------------------------------------
PEXELS_API_KEY = env("PEXELS_API_KEY")
PIXABAY_API_KEY = env("PIXABAY_API_KEY")
CLIP_SECONDS = float(env("CLIP_SECONDS", "7"))

# ---- YouTube upload --------------------------------------------------------
YT_CLIENT_ID = env("YT_CLIENT_ID")
YT_CLIENT_SECRET = env("YT_CLIENT_SECRET")
YT_REFRESH_TOKEN = env("YT_REFRESH_TOKEN")
YT_PRIVACY = env("YT_PRIVACY", "public")  # public | unlisted | private
YT_CATEGORY_ID = env("YT_CATEGORY_ID", "22")  # People & Blogs (27 = Education)

# ---- visuals ---------------------------------------------------------------
W, H = 1920, 1080
FPS = 30
STICKER_SECONDS = float(env("STICKER_SECONDS", "10"))
SEPIA_FOOTAGE = env("SEPIA_FOOTAGE", "1") == "1"
MUSIC_VOLUME = float(env("MUSIC_VOLUME", "0.10"))
