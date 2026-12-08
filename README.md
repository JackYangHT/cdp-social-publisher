# cdp-social-publisher

Publish to Instagram, X/Twitter, Threads, LinkedIn, and Facebook using the
**Chrome DevTools Protocol (CDP)** — no Selenium, no WebDriver, no Playwright
browser downloads. You connect to a Chrome you already run and already logged into.

Built to solve a specific set of problems that drove me up the wall:

- **Some sites ignore programmatic clicks.** Instagram's post wizard and X's Post
  button both silently swallow synthetic JS clicks. This library uses *trusted*
  CDP input events instead, and falls back to keyboard navigation — which
  frequently gets through where clicks do not.
- **You should not have to hand over your session.** No credentials, no tokens,
  no stored passwords. You log in manually once; the browser keeps the session.
- **Nothing should claim success it did not verify.** Every publisher here
  reports success only after checking a real success signature (composer
  cleared, URL returned to root, post count incremented).

## Why CDP instead of Selenium/Playwright

| | Selenium / Playwright | CDP (this project) |
|---|---|---|
| Driver/browser download | Yes | No |
| Detected as automation | Often | Rarely |
| Uses your existing login | Awkward | Native |
| Trusted input events | Workaround needed | First-class |

The trade-off: you must launch Chrome yourself with a debugging port. That is one
line, and it means you keep your own profile, extensions, and logins.

## Requirements

- Python 3.10+
- Google Chrome (or Chromium)
- `pip install -r requirements.txt`

## Quick start

**1. Launch Chrome with remote debugging** (keep this running):

```bash
# Windows
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\chrome-cdp-profile"

# macOS
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --remote-debugging-port=9222 --user-data-dir="$HOME/chrome-cdp-profile"

# Linux
google-chrome --remote-debugging-port=9222 --user-data-dir="$HOME/chrome-cdp-profile"
```

In that window, log into the platforms you want to use, **once**. The session
persists in the profile directory.

**2. Configure**:

```bash
cp .env.example .env
# edit .env — set SOCIAL_WORK_DIR and (optionally) your API keys
```

**3. Check connectivity**:

```bash
python scripts/cdp_probe.py
```

**4. Publish**:

```bash
# Instagram (image is required — no text-only path exists)
python scripts/ig_post.py ./photo.jpg "Your caption here"

# X — prefill and leave the final click to you (most reliable)
python scripts/cdp_x.py "Your post text" --prefill-only

# Full pipeline: verified JSON -> per-platform drafts for approval
python scripts/dispatch_content.py
```

## Architecture

```
scripts/
  config.py            All env-driven config. No hard-coded paths or secrets.
  cdp.py               CDP WebSocket client: trusted clicks, keys, file inputs.
  cdp_x.py             X/Twitter publisher (textarea composer + URL weighting).
  ig_post.py           Instagram publisher (file input + keyboard wizard).
  dispatch_content.py  Verified JSON -> per-platform drafts (+ optional image/audio).
examples/
  verified_doc.example.json   Input schema for the dispatcher.
```

The dispatcher reads documents from `json_db/verified/` and writes one draft per
platform to `json_db/pending/`. Each draft carries its own text, optional media
path, and a `requires_media` flag.

## Input schema

```json
{
  "id": "unique_id",
  "seo_title": "Headline",
  "canonical_url": "https://example.com/post",
  "trend_hashtags": "#Topic #Topic2",
  "image_prompt": "Prompt used for AI image generation",
  "social": {
    "linkedin_b2b": "...",
    "x_post": "...",
    "facebook_threads": "...",
    "instagram_caption": "...",
    "tiktok_caption": "..."
  }
}
```

All fields are optional except one text source. Missing platform keys fall back
to the title.

## Configuration

Everything is environment-driven — see `.env.example`. Nothing is hard-coded, so
you can run this under any brand, path, or account.

| Variable | Purpose |
|---|---|
| `CDP_PORT` | Chrome debugging port (default `9222`) |
| `SOCIAL_WORK_DIR` | Where JSON payloads and media live |
| `BRAND_NAME` / `BRAND_URL` | Used in generated images and captions |
| `DEEPINFRA_API_KEY` | Optional — enables FLUX image generation |
| `ELEVENLABS_API_KEY` | Optional — enables MP3 voiceovers |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Optional — approval notifications |

Every optional integration degrades gracefully when unset.

## Hard-won lessons (please read before filing a bug)

1. **Instagram requires media.** There is no text-only post. The dispatcher
   refuses to write an IG draft without an image rather than producing something
   that can never publish.
2. **Keyboard beats clicks on Instagram.** Its wizard's Next/Share buttons ignore
   synthetic clicks but accept trusted `Input.dispatchKeyEvent`. If a click does
   nothing, try `press_enter()`.
3. **X counts every URL as 23 characters** regardless of actual length.
4. **Never re-click Post blindly.** A duplicate click can double-post or trip rate
   limits. Verify the composer emptied before retrying.
5. **Notification failures must never abort publishing.** Notify last, wrapped.
6. **Never call `logOut`** on a bot token to "fix" authentication — it revokes the
   token permanently. Use `deleteWebhook` instead.
7. **Do not log out of the browser profile.** That is the whole point — the
   session is the credential.

## Security

- No credentials are stored by this project. Authentication lives in your Chrome
  profile, which should never be committed or shared.
- `.env` is gitignored. Do not commit it.
- If you fork this, audit your own `.env` and profile directory before pushing.

## License

MIT — see [LICENSE](LICENSE).
