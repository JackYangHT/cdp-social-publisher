# cdp-social-publisher

**A robot that posts to your social media accounts.**

This is a bot. It drives a Chrome browser you are already logged into, and it
posts to Instagram, X/Twitter, Threads, LinkedIn, and Facebook on your behalf —
no human clicking required. It is automation, not a scheduler dashboard, not an
official API client.

It works by connecting to Chrome's **DevTools Protocol (CDP)** over a WebSocket:
no Selenium, no WebDriver, no Playwright browser downloads, no stored passwords.
You log in manually once in a normal Chrome window; the bot reuses that session
and operates the real web UI the way a person would — typing in the composer,
clicking Post, uploading a file.

## Be clear about what this is

| | |
|---|---|
| **What it is** | Robotic posting. A script that operates a browser to publish content. |
| **What it is not** | An official API client. It does not use Meta's or X's APIs. |
| **How it authenticates** | It reuses your existing Chrome login session. No passwords, tokens, or API keys are stored by this project. |
| **How it posts** | It drives the real website: fills the composer, clicks the button, verifies the result. |
| **Risk** | Any site can change its UI or detect automation and break this. See *Limitations*. |

**Read this before you use it on an account you care about.** Automating a
website may violate that platform's terms of service. Some platforms actively
rate-limit or suspend accounts they believe are bots. This is a real tool with
real consequences on a real account — test on a throwaway account first.

**Licensed AGPL-3.0.** Free to use, modify, and run — but if you host it as a
service for others, you must publish your source under the same licence. See
[License](#license).

## What is present (honest status)

Being straight about what exists and what is proven:

| Component | File | Status |
|---|---|---|
| CDP client (trusted clicks, keys, file upload) | `scripts/cdp.py` | ✅ Works. This is the foundation everything else uses. |
| Instagram publisher | `scripts/ig_post.py` | ✅ Works. Verified against a real account: image upload, caption, publish, post count incremented. |
| X/Twitter publisher | `scripts/cdp_x.py` | ✅ Works. Verified posting to a real account. Has a `--prefill-only` mode that types the post and leaves the final click to you, which is the most reliable path. |
| Content dispatcher | `scripts/dispatch_content.py` | ✅ Works. Verified: turns one input document into per-platform drafts, with a hard guard refusing an Instagram draft that has no image. |
| Connectivity probe | `scripts/cdp_probe.py` | ✅ Works. Reports whether Chrome is reachable and which platforms have an open tab. |
| LinkedIn publisher | `scripts/cdp_linkedin.py` | ⚠️ **Trigger verified; publishing UNVERIFIED.** The "Start a post" trigger was confirmed present on a live feed. But the share modal does **not** open from a CDP-synthesised click, so the editor could not be exercised. Use `--prefill-only` after opening the modal by hand. Treat a failure as "not posted". |
| Threads publisher | `scripts/cdp_threads.py` | ⚠️ **Trigger verified; publishing UNVERIFIED.** The composer trigger (aria-label *"Empty text field. Type to compose a new post."*) was confirmed present on a live feed. But the composer does **not** open from a CDP-synthesised click, so the Lexical editor could not be exercised. Use `--prefill-only`. Treat a failure as "not posted". |
| Facebook | dispatcher emits a draft | ⚠️ **Draft generation works; no publisher.** There is no `cdp_facebook.py`. Post it yourself. |
| TikTok | dispatcher emits a draft | ⚠️ **Archive only.** No publishing path at all. |
| FLUX image generation | `dispatch_content.py` | ⚠️ Requires your own `DEEPINFRA_API_KEY`. Without it, it falls back to a flat 1080×1080 generated placeholder image (still a valid image, just not AI art). |
| ElevenLabs voiceover | `dispatch_content.py` | ⚠️ Requires your own `ELEVENLABS_API_KEY`. Optional; skipped if unset. |
| Telegram approval notifications | not included | ❌ **Not in this repo.** The private deployment this came from had an approval-button flow; it is not published here. |

So: **Instagram and X are the only two publishers verified end to end.**
LinkedIn and Threads have their triggers verified but their editors unverified —
see the note below, and each file's own docstring.

### Why LinkedIn and Threads do not fully work

Both platforms **ignore clicks synthesised through CDP.** The trigger element is
found, a trusted `Input.dispatchMouseEvent` is dispatched, and nothing happens —
the modal or composer simply does not open.

This is the same anti-automation behaviour that X exhibits, and it is the reason
the `--prefill-only` pattern exists: fill the editor for the user, then let them
make one real click. It is not a bug in this code; it is the platforms defending
themselves, and working around it reliably was not achieved here.

If you can make the click land, that is a genuinely valuable contribution.

### Help wanted — the gaps above are open work

Those gaps are not dead ends, they are unclaimed tasks:

- **Make LinkedIn's share modal open from a CDP click** — the trigger is
  `div[role=button][aria-label="Start a post"]`; the click is being ignored.
- **Make Threads' composer open from a CDP click** — the trigger is the
  `div[role=button]` with aria-label *"Empty text field. Type to compose a new
  post."*
- `scripts/cdp_facebook.py` — publisher for Facebook (drafts already exist)
- **A test suite** — there is none

`ig_post.py` and `cdp_x.py` are the two fully working examples to copy. See
[CONTRIBUTING.md](CONTRIBUTING.md) for setup, the non-negotiable rules, and the
full help-wanted list.

## Requirements

- Python 3.10+
- Google Chrome (or Chromium)
- Your own accounts on the platforms you want to use
- `pip install -r requirements.txt`

## Setup — step by step

### 1. Install dependencies

```bash
git clone https://github.com/JackYangHT/cdp-social-publisher.git
cd cdp-social-publisher
pip install -r requirements.txt
```

### 2. Launch Chrome with remote debugging

The bot attaches to a Chrome you started with a debugging port. Use a **separate
profile directory** so you do not disturb your everyday browser:

```bash
# Windows
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\chrome-cdp-profile"

# macOS
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome \
  --remote-debugging-port=9222 --user-data-dir="$HOME/chrome-cdp-profile"

# Linux
google-chrome --remote-debugging-port=9222 --user-data-dir="$HOME/chrome-cdp-profile"
```

Leave this Chrome window open. It is your bot's browser.

### 3. Log in — once, by hand

In that Chrome window, go to each platform and log in normally. Then open a tab
and leave it on the site (e.g. `instagram.com`, `x.com`). The bot finds and uses
that tab.

You only do this once. The session persists in the profile directory, so restart
the browser later and you stay logged in. **Do not log out** — the session *is*
the credential.

### 4. Configure

```bash
cp .env.example .env
```

Open `.env` and set at minimum:

```
SOCIAL_WORK_DIR=D:/cdp-social-publisher/work
```

Everything is optional except the working directory. See the configuration table
below for the rest.

### 5. Verify the connection

```bash
python scripts/cdp_probe.py
```

You should see Chrome reachable on port 9222 and a list of open tabs. If this
fails, the bot will not work — fix this first.

### 6. Post something

```bash
# Instagram — an image is REQUIRED. There is no text-only post.
python scripts/ig_post.py ./photo.jpg "Your caption here"

# X — type the post, then click Post yourself (most reliable)
python scripts/cdp_x.py "Your post text" --prefill-only

# X — attempt the full post, including the final click
python scripts/cdp_x.py "Your post text"

# Full pipeline: one input document -> per-platform drafts
mkdir -p work/json_db/verified
cp examples/verified_doc.example.json work/json_db/verified/
python scripts/dispatch_content.py
```

The dispatcher writes drafts to `work/json_db/pending/`. It generates drafts; it
does not publish Threads/LinkedIn/Facebook (see the status table).

## How it works

```
scripts/
  config.py            All config, env-driven. No hard-coded paths or secrets.
  cdp.py               CDP WebSocket client: trusted clicks, key events, file inputs.
  cdp_probe.py         Is Chrome up? Which platforms have a tab open?
  ig_post.py           Instagram publisher (file input + keyboard wizard).
  cdp_x.py             X/Twitter publisher (textarea composer + URL weighting).
  dispatch_content.py  One document -> per-platform drafts, with a media guard.
examples/
  verified_doc.example.json   Input schema for the dispatcher.
```

The dispatcher reads every JSON in `<SOCIAL_WORK_DIR>/json_db/verified/` and
writes one draft per platform into `json_db/pending/`. Each draft carries its
own text, an optional media path, and a `requires_media` flag.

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
| `CDP_HOST` / `CDP_PORT` | Chrome debugging endpoint (default `127.0.0.1:9222`) |
| `SOCIAL_WORK_DIR` | Where JSON payloads and media live |
| `BRAND_NAME` / `BRAND_URL` | Used in generated images and captions |
| `DEEPINFRA_API_KEY` | Optional — enables FLUX image generation |
| `ELEVENLABS_API_KEY` | Optional — enables MP3 voiceovers |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Optional — approval notifications (feature not included in this repo) |

Every optional integration degrades gracefully when unset. With no
`DEEPINFRA_API_KEY`, images fall back to a generated placeholder.

## Limitations — read before filing a bug

1. **This breaks when websites change.** It drives real UI, so any redesign,
   new modal, or A/B test can break a publisher. Expect maintenance.
2. **Platforms can detect and block automation.** Instagram and X both have
   anti-bot behaviour. X in particular sometimes swallows the final Post click;
   that is why `--prefill-only` exists.
3. **Only Instagram and X publish.** Threads/LinkedIn/Facebook produce drafts
   only. TikTok is archive-only.
4. **Instagram requires media.** No text-only post exists. The dispatcher refuses
   to write an IG draft without an image rather than produce something that can
   never publish.
5. **Keyboard beats clicks on Instagram.** Its Next/Share buttons ignore
   synthetic JS clicks but accept trusted `Input.dispatchKeyEvent`.
6. **X counts every URL as 23 characters** regardless of real length.
7. **Never re-click Post blindly.** A duplicate click can double-post or trip
   rate limits. Verify the composer emptied before retrying.
8. **Do not automate an account you cannot afford to lose.** Use a test account
   first. You accept the risk.

## Security

- This project stores **no credentials**. Authentication lives entirely in your
  Chrome profile.
- Your Chrome profile directory contains live session cookies. **Never commit or
  share it.** It is the keys to your accounts.
- `.env` is gitignored. Do not commit it.
- The bot listens on your local CDP port. Do not expose port 9222 to a network.
- If you fork this, audit your own `.env` and profile directory before pushing.

## License

**AGPL-3.0** — see [LICENSE](LICENSE). No warranty. Use at your own risk.

This is a strong copyleft licence. In short: you may use, modify, and run this
software freely, **but if you run it as a network service for others, you must
release your source under AGPL-3.0 as well.** You cannot take this code, improve
it, host it, and keep your changes closed. See the LICENSE file for the binding
terms — the text here is a summary, not the agreement.

### If AGPL-3.0 blocks you

Many organisations ban AGPL-3.0 outright — Google, Meta, and most large
companies have blanket policies against it. If that is the only thing stopping
you from using this, **you are not stuck**, and you are exactly the kind of user
this project wants.

**Open a [GitHub Issue](../../issues) and say so.** A permissive licence
(MIT, or Apache-2.0) can be granted to you specifically. This is dual
licensing: the project stays AGPL-3.0 by default, and a different licence is
available on request where AGPL is a genuine blocker.

The same applies if you want to contribute a fix — in particular, the ignored-
click problem that stops LinkedIn and Threads from publishing (see *Why LinkedIn
and Threads do not fully work* above). If you can solve that, AGPL should not be
the reason it doesn't happen.

Be aware this is granted at the maintainer's discretion, not automatically, and
I may say no. Ask before you build on it.

## Contributing

Contributions are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). The most
useful contribution right now is a publisher for Threads, LinkedIn, or Facebook.
