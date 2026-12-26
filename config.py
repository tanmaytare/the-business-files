from __future__ import annotations

import os
import shutil
from pathlib import Path
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent
load_dotenv(ROOT_DIR / ".env")

BRAND_NAME = os.getenv("BRAND_NAME", "THE BUSINESS FILES").strip()
CAPTION_CTA = os.getenv(
    "CAPTION_CTA",
    "📩 DM us to tell your business story to the world!",
).strip()
OUTPUT_DIR = ROOT_DIR / "output"
DATA_DIR = ROOT_DIR / "data"
ASSETS_DIR = ROOT_DIR / "assets"
BRAND_DIR = ASSETS_DIR / "brand"
OUTRO_LOGO_PATH = BRAND_DIR / "logo_profile_icon.jpg"
OUTRO_SECONDS = 3.0
MUSIC_DIR = ASSETS_DIR / "music"

HISTORY_FILE = DATA_DIR / "history.json"
PUBLISH_LOG_CSV = DATA_DIR / "publish_log.csv"

# Video format (Reels / Shorts 9:16 vertical HD)
VIDEO_WIDTH = 1080
VIDEO_HEIGHT = 1920
VIDEO_FPS = 30
TARGET_MIN_SECONDS = 42
TARGET_MAX_SECONDS = 62
CROSSFADE_SECONDS = 0.45

# Brand palette (documentary noir + editorial gold)
BG_DARK = (10, 14, 22)
BG_MID = (18, 25, 38)
ACCENT_GOLD = (245, 185, 66)
ACCENT_GOLD_HEX = "42B9F5"  # ASS uses &HBBGGRR&
ACCENT_RED = (214, 69, 69)
TEXT_WHITE = (245, 247, 250)
TEXT_MUTED = (165, 175, 192)

# Voice settings (free edge-tts default; set USE_ELEVENLABS=true to opt into ElevenLabs API)
USE_ELEVENLABS = os.getenv("USE_ELEVENLABS", "false").strip().lower() in {"1", "true", "yes"}
ELEVENLABS_API_KEY = os.getenv("ELEVENLABS_API_KEY", "").strip()
ELEVENLABS_VOICE_ID = os.getenv("ELEVENLABS_VOICE_ID", "FmBhnvP58BK0vz65OOj7").strip()
ELEVENLABS_MODEL_ID = os.getenv("ELEVENLABS_MODEL_ID", "eleven_multilingual_v2").strip()
TTS_VOICE = os.getenv("TTS_VOICE", "en-IN-PrabhatNeural").strip()
TTS_RATE = os.getenv("TTS_RATE", "+22%").strip()
TTS_VOLUME = "+0%"

# Content niche pillars (rotated automatically)
NICHE_CATEGORIES = [
    "Indian Startups",
    "Billionaire Stories",
    "Business Success Stories",
    "Company Secrets",
    "Money & Finance",
    "Business Rivalries & Mysteries",
]

# API keys & optional integrations
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip()
UNSPLASH_ACCESS_KEY = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()
PIXABAY_API_KEY = os.getenv("PIXABAY_API_KEY", "").strip()
PEXELS_API_KEY = os.getenv("PEXELS_API_KEY", "").strip()

# Publishing flags (kept disabled until video quality is verified)
PUBLISH_ENABLED = os.getenv("PUBLISH_ENABLED", "false").strip().lower() in {"1", "true", "yes"}
YOUTUBE_CLIENT_ID = os.getenv("YOUTUBE_CLIENT_ID", "").strip()
YOUTUBE_CLIENT_SECRET = os.getenv("YOUTUBE_CLIENT_SECRET", "").strip()
YOUTUBE_REFRESH_TOKEN = os.getenv("YOUTUBE_REFRESH_TOKEN", "").strip()
META_ACCESS_TOKEN = os.getenv("META_ACCESS_TOKEN", "").strip()
INSTAGRAM_ACCOUNT_ID = os.getenv("INSTAGRAM_ACCOUNT_ID", "").strip()
FACEBOOK_PAGE_ID = os.getenv("FACEBOOK_PAGE_ID", "").strip()
PUBLIC_VIDEO_URL = os.getenv("PUBLIC_VIDEO_URL", "").strip()

# Notifications
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "").strip()
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "").strip()


def get_ffmpeg_exe() -> str:
    """Return system ffmpeg path, or fall back to imageio-ffmpeg bundled binary."""
    system_ffmpeg = shutil.which("ffmpeg")
    if system_ffmpeg:
        return system_ffmpeg
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception as exc:
        raise RuntimeError(
            "FFmpeg not found. Install ffmpeg or run `pip install imageio-ffmpeg`."
        ) from exc


def find_font(bold: bool = True) -> str:
    """Locate a crisp sans-serif font across Windows, Linux (GitHub Actions), and macOS."""
    if bold:
        candidates = [
            # Windows
            r"C:\Windows\Fonts\segoeuib.ttf",
            r"C:\Windows\Fonts\arialbd.ttf",
            r"C:\Windows\Fonts\calibrib.ttf",
            r"C:\Windows\Fonts\tahomabd.ttf",
            # Linux
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
            # macOS
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
        ]
    else:
        candidates = [
            r"C:\Windows\Fonts\segoeui.ttf",
            r"C:\Windows\Fonts\arial.ttf",
            r"C:\Windows\Fonts\calibri.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
            "/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf",
            "/System/Library/Fonts/Supplemental/Arial.ttf",
        ]

    for path in candidates:
        if os.path.exists(path):
            return path
    return ""


def get_ass_font_name() -> str:
    """Pick a clean font family name available to libass on the current OS."""
    if os.name == "nt":
        return "Arial"
    return "DejaVu Sans"


def ensure_dirs() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    MUSIC_DIR.mkdir(parents=True, exist_ok=True)
