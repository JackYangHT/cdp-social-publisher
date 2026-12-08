# Contributing

Thanks for considering it. This project is small and there is real work available.

## The most useful thing you can do

**Write a publisher for Threads, LinkedIn, or Facebook.** Right now the
dispatcher generates drafts for those platforms, but there is no script that
actually posts them. `scripts/ig_post.py` and `scripts/cdp_x.py` are the two
working examples — a new publisher should follow the same shape.

See [Help wanted](#help-wanted) below for the full list.

## Before you start

1. Read the [README](README.md), especially *What is present (honest status)* and
   *Limitations*. The README is deliberately honest about what does not work.
2. Check [open issues](../../issues) — someone may already be on it.
3. For anything larger than a bug fix, **open an issue first** so we don't both
   build the same thing. Say what you plan and wait for a reply.

## Setting up a dev environment

```bash
git clone https://github.com/JackYangHT/cdp-social-publisher.git
cd cdp-social-publisher
pip install -r requirements.txt

# Launch Chrome with a debugging port (use a scratch profile)
chrome.exe --remote-debugging-port=9222 --user-data-dir="C:\chrome-cdp-profile"

cp .env.example .env
# edit .env, set SOCIAL_WORK_DIR

python scripts/cdp_probe.py   # should report Chrome reachable
```

You need live accounts to test against. **Use test accounts, not accounts you
care about.** Automation can trip anti-bot protections, and you should not be
risking your real profile while developing.

## How to test your change

There is no test suite. Be upfront about that — if you add one, that is a very
welcome contribution. For now:

1. Run `python scripts/cdp_probe.py` and confirm Chrome is reachable.
2. Exercise your change against a **real** platform and confirm the post actually
   appeared in the browser.
3. If you touched the dispatcher, run it end to end:
   ```bash
   mkdir -p work/json_db/verified
   cp examples/verified_doc.example.json work/json_db/verified/
   python scripts/dispatch_content.py
   ```
   and check the drafts in `work/json_db/pending/`.

In your pull request, **say exactly what you tested and what you did not.** "I
verified this posts to a real Instagram account" is worth more than any amount of
description.

## Non-negotiable rules

These are hard requirements. A PR that breaks one will be sent back.

1. **Never claim success that was not verified.** A publisher must confirm a real
   success signature before reporting it posted — composer cleared, URL returned
   to root, post count incremented. Reporting a post that did not happen is the
   worst possible bug in this project.
2. **Never store credentials.** No passwords, tokens, or API keys in code.
   Authentication lives in the Chrome profile. Everything else goes in `.env`,
   which is gitignored.
3. **Never commit `.env` or a Chrome profile directory.** A profile contains live
   session cookies — committing one hands over your accounts.
4. **Never call `logOut`** on a bot token to "fix" authentication. It revokes the
   token permanently. Use `deleteWebhook` instead.
5. **No hard-coded paths, brand names, or IDs.** Everything environment-specific
   goes through `config.py`. The project must run under any brand, path, or
   account.
6. **Instagram requires media.** There is no text-only post. Do not add a code
   path that tries.
7. **Do not click Post twice.** A duplicate click can double-post or trip rate
   limits. Verify the composer emptied before any retry.

## Code style

- Match the existing files. They are the style guide.
- Type hints on function signatures.
- Comments explain **why**, not what. If a workaround exists, say what it works
  around — several of these exist because a platform silently rejects synthetic
  clicks.
- Keep publishers self-contained: one file per platform, callable from the
  command line, with a `usage:` line in the `__main__` block.
- Prefer a clear failure over a quiet one. If something cannot work, raise or
  print and exit non-zero.

## Pull request checklist

- [ ] The change is described, including **what you tested and what you didn't**
- [ ] No secrets, `.env`, or profile directories in the diff
- [ ] No hard-coded paths, brands, or account IDs
- [ ] Ran against a real platform and confirmed the actual result
- [ ] README updated if behaviour or status changed (the status table must stay
      truthful)

Small, focused PRs get merged fastest. One platform per PR, please.

## Help wanted

These are the real gaps. Pick one and open an issue:

| Task | Difficulty | Notes |
|---|---|---|
| Make LinkedIn's share modal open from a CDP click | Medium | `scripts/cdp_linkedin.py` finds `div[role=button][aria-label="Start a post"]` and clicks it, but the modal never opens — synthetic clicks appear to be ignored. Getting this to land would make the whole LinkedIn flow work. |
| Make Threads' composer open from a CDP click | Medium | `scripts/cdp_threads.py` finds the composer trigger (aria-label *"Empty text field. Type to compose a new post."*) and clicks it, but the composer never opens. Same likely cause. |
| `scripts/cdp_facebook.py` | Medium | Draft generation already exists; only publishing is missing. |
| A test suite | Any | There is none. Even a small one that exercises the dispatcher would help. |
| Better Instagram success detection | Medium | Currently infers success from a redirect and post count. |
| A `--dry-run` mode | Easy | Generate and print what would be posted, touch nothing. |

The `--prefill-only` pattern used by `cdp_x.py`, `cdp_linkedin.py`, and
`cdp_threads.py` is the current answer to ignored clicks: fill the editor, then
let the user make one real click. Improving on that is the highest-value work in
this repo.

## Licence

By contributing, you agree your contribution is licensed under
**AGPL-3.0** — the same licence as this project. Note that this is a strong
copyleft licence: anyone who runs this code as a network service must release
their source under the same terms.

**If AGPL-3.0 blocks you** — many companies ban it outright — open an issue and
say so. A permissive licence such as MIT or Apache-2.0 can be granted to you
specifically, at the maintainer's discretion. Don't let the licence stop you
fixing the ignored-click problem; that is the most valuable contribution here.
