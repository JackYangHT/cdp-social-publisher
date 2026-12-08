#!/usr/bin/env python3
"""
Content dispatcher: turns one verified document into per-platform drafts.

Reads every JSON in <JSON_DB>/verified/, builds a platform-specific variant
(text + optional image/audio), and writes one draft per platform into
<PENDING_DIR>/ for human approval.

Design notes (learned the hard way):
  * Image generation is attempted once per document and attached to EVERY
    platform variant. Instagram has no text-only path, so an IG draft without
    an image is refused loudly rather than written as unpostable.
  * A notification failure (e.g. Telegram down) must NEVER abort draft writing.
    The draft file is on disk first; notify second, wrapped in try/except.
  * Pinterest/IG-style platforms are square-first: 1080x1080.
"""

from __future__ import annotations

import json
import os
import re
import sys
import time
from pathlib import Path

import requests

from config import (
    AUDIO_DIR,
    BRAND_NAME,
    DEFAULT_IMAGE_SIZE,
    DEEPINFRA_API_KEY,
    ELEVENLABS_API_KEY,
    IMAGE_DIR,
    PENDING_DIR,
    POSTED_DIR,
    TELEGRAM_BOT_TOKEN,
    TELEGRAM_CHAT_ID,
    VERIFIED_DIR,
    ensure_dirs,
)

# Platforms the dispatcher will actively emit drafts for.
ACTIVE_PLATFORMS = ["linkedin", "x", "facebook", "instagram", "threads", "tiktok"]

FLUX_URL = "https://api.deepinfra.com/v1/inference/black-forest-labs/FLUX-1-schnell"


def _has_key(k: str) -> bool:
    return bool(k) and not k.startswith("your_") and "***" not in k


# ---------------------------------------------------------------- images ----

def generate_image(prompt: str, out_path: Path, *, size: int = DEFAULT_IMAGE_SIZE) -> bool:
    """Generate a square image via FLUX on DeepInfra; fall back to a PIL card."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if _has_key(DEEPINFRA_API_KEY):
        try:
            resp = requests.post(
                FLUX_URL,
                headers={
                    "Authorization": f"Bearer {DEEPINFRA_API_KEY}",
                    "Content-Type": "application/json",
                },
                json={"prompt": prompt, "width": size, "height": size},
                timeout=120,
            )
            if resp.status_code == 200:
                data = resp.json()
                # DeepInfra FLUX returns {"images": ["<base64 jpeg>"]}.
                images = data.get("images") or []
                if images:
                    import base64

                    b64 = images[0].split(",", 1)[-1]
                    out_path.write_bytes(base64.b64decode(b64))
                    print(f"[dispatch]  image via FLUX ({out_path.stat().st_size} bytes)")
                    return True
            print(f"[dispatch]  FLUX error {resp.status_code}: {resp.text[:120]}")
        except Exception as e:
            print(f"[dispatch]  FLUX unavailable: {e}")

    # Fallback: a plain square card so downstream platforms still have media.
    try:
        from PIL import Image, ImageDraw

        img = Image.new("RGB", (size, size), (18, 24, 38))
        d = ImageDraw.Draw(img)
        d.rectangle([24, 24, size - 24, size - 24], outline=(0, 119, 255), width=3)
        d.text((60, 60), prompt[:110], fill=(235, 240, 250))
        d.text((60, size - 80), BRAND_NAME, fill=(0, 119, 255))
        img.save(out_path)
        print(f"[dispatch]  image via PIL fallback {size}x{size}")
        return True
    except Exception as e:
        print(f"[dispatch]  image generation failed entirely: {e}")
        return False


# ---------------------------------------------------------------- audio -----

def generate_audio(text: str, out_path: Path, *, voice_id: str = "") -> bool:
    """Optional MP3 voiceover via ElevenLabs. Silently skipped when unconfigured."""
    if not _has_key(ELEVENLABS_API_KEY):
        print("[dispatch]  SKIP audio: ELEVENLABS_API_KEY not configured")
        return False
    voice_id = voice_id or os.environ.get("ELEVENLABS_VOICE_ID", "")
    if not voice_id:
        print("[dispatch]  SKIP audio: ELEVENLABS_VOICE_ID not set")
        return False
    try:
        out_path.parent.mkdir(parents=True, exist_ok=True)
        r = requests.post(
            f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}",
            headers={"xi-api-key": ELEVENLABS_API_KEY, "Content-Type": "application/json",
                     "Accept": "audio/mpeg"},
            json={"text": text, "model_id": "eleven_multilingual_v2"},
            timeout=120,
        )
        if r.status_code == 200:
            out_path.write_bytes(r.content)
            return True
        print(f"[dispatch]  ElevenLabs error {r.status_code}")
    except Exception as e:
        print(f"[dispatch]  ElevenLabs unavailable: {e}")
    return False


# ---------------------------------------------------------------- notify ----

def notify_telegram(text: str) -> bool:
    """Best-effort approval ping. Never raises — callers must not be aborted."""
    if not _has_key(TELEGRAM_BOT_TOKEN) or not TELEGRAM_CHAT_ID:
        return False
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": text[:4000],
                  "parse_mode": "Markdown"},
            timeout=15,
        )
        return r.status_code == 200
    except Exception as e:
        print(f"[dispatch]  telegram notify failed (continuing): {e}")
        return False


# ---------------------------------------------------------------- variants --

def _doc_id(doc: dict, path: Path) -> str:
    return doc.get("id") or path.stem


def build_variants(doc: dict, image_path: Path | None) -> dict[str, dict]:
    """
    Build per-platform variants from a verified document.

    Recognised keys in `doc` (all optional except one text source):
      linkedin_b2b, facebook_threads, x_post, threads_post, tiktok_caption,
      instagram_caption, seo_title
    """
    soc = doc.get("social") or {}
    title = doc.get("seo_title") or doc.get("title") or ""
    link = doc.get("canonical_url") or doc.get("url") or ""
    tags = doc.get("trend_hashtags") or doc.get("hashtags") or ""

    def with_link(body: str) -> str:
        return f"{body}\n\n{link}" if link and link not in body else body

    variants: dict[str, dict] = {}

    linkedin = soc.get("linkedin_b2b") or with_link(title)
    variants["linkedin"] = {"text": linkedin, "requires_media": False}

    variants["x"] = {
        "text": soc.get("x_post") or with_link(title),
        "requires_media": False,
    }
    variants["facebook"] = {
        "text": soc.get("facebook_threads") or with_link(title),
        "requires_media": False,
    }
    variants["threads"] = {
        "text": soc.get("threads_post") or soc.get("facebook_threads") or with_link(title),
        "requires_media": False,
    }
    variants["instagram"] = {
        "text": soc.get("instagram_caption") or soc.get("facebook_threads") or title,
        "requires_media": True,  # Instagram is image-only: no text-only path.
    }
    variants["tiktok"] = {
        "text": soc.get("tiktok_caption") or title,
        "requires_media": False,
    }

    # Attach the shared media to every variant that can carry it.
    for name, v in variants.items():
        v["image_path"] = str(image_path) if image_path else None
        v["hashtags"] = tags
    return variants


# ---------------------------------------------------------------- main ------

def dispatch_document(doc_path: Path) -> list[Path]:
    doc = json.loads(doc_path.read_text(encoding="utf-8"))
    doc_id = _doc_id(doc, doc_path)

    image_path = None
    prompt = doc.get("image_prompt") or f"{doc.get('seo_title', doc_id)} — {BRAND_NAME}"
    candidate = IMAGE_DIR / f"social_img_{doc_id}.png"
    if generate_image(prompt, candidate):
        image_path = candidate

    variants = build_variants(doc, image_path)
    written: list[Path] = []

    for platform in ACTIVE_PLATFORMS:
        v = variants.get(platform)
        if not v:
            continue
        # Hard guard: never write an unpostable image-only draft.
        if v.get("requires_media") and not v.get("image_path"):
            print(f"[dispatch]  REFUSE {platform} draft for {doc_id}: requires media, none generated")
            continue

        draft = {
            "id": f"{doc_id}_{platform}",
            "doc_id": doc_id,
            "platform": platform,
            "text": v["text"],
            "hashtags": v.get("hashtags", ""),
            "image_path": v.get("image_path"),
            "requires_media": v.get("requires_media", False),
            "approval_status": "pending",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        }
        out = PENDING_DIR / f"social_post_{doc_id}_{platform}.json"
        out.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
        written.append(out)
        print(f"[dispatch]  draft -> {out.name} (image={'yes' if draft['image_path'] else 'no'})")

    # Notify LAST and never let it break the run.
    if written:
        notify_telegram(
            f"*{len(written)} drafts pending approval*\n"
            + "\n".join(f"- {p.stem}" for p in written)
        )
    return written


def main() -> int:
    ensure_dirs()
    docs = sorted(VERIFIED_DIR.glob("*.json"))
    if not docs:
        print(f"[dispatch] no verified docs in {VERIFIED_DIR}")
        return 0
    total = 0
    for d in docs:
        try:
            total += len(dispatch_document(d))
        except Exception as e:
            print(f"[dispatch] FAILED {d.name}: {e}")
    print(f"[dispatch] done — {total} drafts written to {PENDING_DIR}")
    print(f"[dispatch] Active platforms: {ACTIVE_PLATFORMS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
