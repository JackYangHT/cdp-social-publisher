"""
Central configuration for cdp-social-publisher.

Everything environment-specific lives here and is read from environment variables
(or a .env file) — no paths, IDs, tokens, or brand names are hard-coded anywhere
else in this project.
"""

from __future__ import annotations

import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    # Load a .env from CWD or the user's home if present.
    for _p in (Path.cwd() / ".env", Path.home() / ".env"):
        if _p.exists():
            load_dotenv(_p)
            break
except ImportError:  # dotenv is optional; env vars still work
    pass


class ConfigError(RuntimeError):
    """Raised when required configuration is missing or still a placeholder."""


def _env(name: str, default: str = "", *, required: bool = False) -> str:
    val = (os.environ.get(name) or default).strip()
    if required and (not val or val.startswith("your_") or "***" in val):
        raise ConfigError(
            f"{name} is missing or still a placeholder. Set a real value in your "
            f"environment or .env file."
        )
    return val


# --- Chrome / CDP ---------------------------------------------------------
CDP_HOST = _env("CDP_HOST", "127.0.0.1")
CDP_PORT = int(_env("CDP_PORT", "9222"))
CDP_HTTP = f"http://{CDP_HOST}:{CDP_PORT}"

# --- Working directories --------------------------------------------------
# Point WORK_DIR at wherever you keep JSON payloads and media output.
WORK_DIR = Path(_env("SOCIAL_WORK_DIR", str(Path.cwd())))
JSON_DB = Path(_env("SOCIAL_JSON_DB", str(WORK_DIR / "json_db")))
VERIFIED_DIR = JSON_DB / "verified"
PENDING_DIR = JSON_DB / "pending"
POSTED_DIR = JSON_DB / "posted"
MEDIA_DIR = Path(_env("SOCIAL_MEDIA_DIR", str(WORK_DIR / "media_output")))
IMAGE_DIR = MEDIA_DIR / "images"
AUDIO_DIR = MEDIA_DIR / "audio"

# --- Credentials (optional per-feature) -----------------------------------
TELEGRAM_BOT_TOKEN = _env("TELEGRAM_BOT_TOKEN")
TELEGRAM_CHAT_ID = _env("TELEGRAM_CHAT_ID")
DEEPINFRA_API_KEY = _env("DEEPINFRA_API_KEY")
ELEVENLABS_API_KEY = _env("ELEVENLABS_API_KEY")

# --- Branding (override for your own deployment) --------------------------
BRAND_NAME = _env("BRAND_NAME", "Your Company")
BRAND_URL = _env("BRAND_URL", "https://example.com")
AUTHOR_NAME = _env("AUTHOR_NAME", "")

# --- Media defaults -------------------------------------------------------
# Square-first: Instagram/Pinterest-style platforms want 1:1.
DEFAULT_IMAGE_SIZE = int(_env("DEFAULT_IMAGE_SIZE", "1080"))

# --- Platform posting hooks ----------------------------------------------
# Maps a platform key to the module that knows how to publish there.
POSTING_SCRIPTS: dict[str, str | None] = {
    "linkedin": "cdp_linkedin",
    "x": "cdp_x",
    "facebook": "cdp_facebook",
    "instagram": "ig_post",
    "threads": "threads_post",
    "tiktok": None,  # archive only
}


def ensure_dirs() -> None:
    for d in (VERIFIED_DIR, PENDING_DIR, POSTED_DIR, IMAGE_DIR, AUDIO_DIR):
        d.mkdir(parents=True, exist_ok=True)
