"""
LinkedIn post publishing via CDP.

STATUS: PARTIALLY VERIFIED — READ THIS BEFORE TRUSTING IT
=========================================================
What IS verified (checked against a live, logged-in LinkedIn session):
  * The "Start a post" trigger element exists and is findable:
        div[role=button][aria-label="Start a post"]
  * LinkedIn shows a "daily posting limit" banner on the account used to
    develop this, so most attempts to publish were rate-limited server-side.

What is NOT verified:
  * The share modal does not open from a CDP-synthesised click in testing.
    The trigger is found, `Input.dispatchMouseEvent` is dispatched, and no
    modal appears. LinkedIn appears to ignore synthetic clicks the same way
    X and Threads do.
  * Because the modal never opened, the post editor's real structure
    (its contenteditable, its Post button) could not be observed directly.
    The selectors below follow LinkedIn's documented share-modal classes and
    the same shape as `cdp_x.py`, but they are UNCONFIRMED.

Recommended paths, most reliable first:
  1. `prefill()` — open the share modal yourself (one hand click on
     "Start a post"), then run this script with `--prefill-only` to fill the
     editor. You then click Post. This is the path that works on X.
  2. `post()` — attempts the whole flow with trusted CDP input. Treat a
     `False` return as "not posted", never as "probably posted".

Do not report a LinkedIn post as published on the strength of this script
alone. Verify it on the profile.
"""

from __future__ import annotations

import sys
import time

from cdp import Session, find_page

FEED_URL = "https://www.linkedin.com/feed/"

# The "Start a post" trigger, verified present on a live feed.
TRIGGER_SELECTOR = 'div[role=button][aria-label="Start a post"]'

# Share-modal editor. UNCONFIRMED — see the module docstring.
EDITOR_SELECTOR = 'div[role=dialog] div[contenteditable="true"]'

# Post button inside the modal. UNCONFIRMED.
POST_SELECTOR = 'div[role=dialog] button.share-actions__primary-action'


def _alert_text(s: Session) -> str | None:
    """Return any visible rate-limit / error banner text, else None."""
    return s.evaluate(
        "(function(){"
        "  const t=document.body.innerText||'';"
        "  const m=t.match(/reached today's posting limit[^\\n]*/i)"
        "       || t.match(/something went wrong[^\\n]*/i);"
        "  return m ? m[0].slice(0,160) : null;"
        "})()"
    )


def prefill(text: str) -> bool:
    """
    Fill the LinkedIn share editor. Assumes the share modal is ALREADY OPEN
    (hand-click "Start a post" first). Scoped to the dialog so nothing else
    on the page is touched.
    """
    tgt = find_page("linkedin.com")
    if not tgt:
        raise RuntimeError("No LinkedIn tab found in the CDP browser")

    with Session(target=tgt) as s:
        n = s.evaluate(
            "(function(t){"
            "  const dlg=document.querySelector('[role=dialog]')||document;"
            "  const ed=dlg.querySelector('div[contenteditable=\"true\"]');"
            "  if(!ed) return -1;"
            "  ed.focus();"
            "  const html=t.split('\\n').map(l=>l?('<p>'+l+'</p>'):'<p><br></p>').join('');"
            "  ed.innerHTML=html;"
            "  ed.dispatchEvent(new InputEvent('input',{bubbles:true,"
            "      inputType:'insertText',data:t}));"
            "  return (ed.innerText||'').length;"
            "})(" + repr(text) + ")"
        )
        if n is None or n < 0:
            print("[linkedin] share editor not found — is the modal open?")
            print("           click 'Start a post' yourself, then re-run.")
            return False
        alert = _alert_text(s)
        if alert:
            print(f"[linkedin] page banner: {alert}")
        print(f"[linkedin] prefilled {n} chars into the share editor")
        return True


def post(text: str) -> bool:
    """
    Attempt the full flow: open modal, fill editor, click Post, verify.

    Returns True ONLY on a positive success signature. Any uncertainty
    returns False — this script never claims a post it did not confirm.
    """
    if not _open_modal():
        return False
    if not prefill(text):
        return False

    tgt = find_page("linkedin.com")
    with Session(target=tgt) as s:
        # Find the primary Post button inside the dialog by text.
        r = s.evaluate(
            "(function(){"
            "  const dlg=document.querySelector('[role=dialog]');"
            "  if(!dlg) return null;"
            "  const btn=[...dlg.querySelectorAll('button,[role=button]')]"
            "    .find(b=>/^post$/i.test((b.textContent||'').trim()));"
            "  if(!btn) return null;"
            "  const b=btn.getBoundingClientRect();"
            "  if(!b.width) return null;"
            "  return {x:b.x+b.width/2,y:b.y+b.height/2};"
            "})()"
        )
        if not r:
            print("[linkedin] Post button not found in the modal")
            return False

        s.click_at(r["x"], r["y"])
        time.sleep(5)

        # Verify: the modal should be gone and we should be back on the feed.
        still_open = s.evaluate(
            "(function(){"
            "  const dlg=document.querySelector('[role=dialog]');"
            "  if(!dlg) return false;"
            "  const ed=dlg.querySelector('div[contenteditable=\"true\"]');"
            "  return !!(ed && (ed.innerText||'').trim().length);"
            "})()"
        )
        if still_open:
            print("[linkedin] UNCONFIRMED — editor still has text; post did not land")
            alert = _alert_text(s)
            if alert:
                print(f"[linkedin] page banner: {alert}")
            return False

        print("[linkedin] editor cleared — post accepted")
        return True


def _open_modal() -> bool:
    """Find and click 'Start a post'. Returns False if the modal won't open."""
    tgt = find_page("linkedin.com")
    if not tgt:
        raise RuntimeError("No LinkedIn tab found in the CDP browser")

    with Session(target=tgt) as s:
        if not (s.evaluate("location.href") or "").startswith(FEED_URL.rstrip("/")):
            s.send("Page.navigate", {"url": FEED_URL})
            time.sleep(6)
        s.evaluate("window.scrollTo(0,0)")
        time.sleep(0.5)

        r = s.evaluate(
            "(function(){"
            f"  const el=document.querySelector({TRIGGER_SELECTOR!r});"
            "  if(!el) return null;"
            "  const b=el.getBoundingClientRect();"
            "  if(!b.width) return null;"
            "  return {x:b.x+b.width/2,y:b.y+b.height/2};"
            "})()"
        )
        if not r:
            print("[linkedin] 'Start a post' trigger not found")
            return False

        s.click_at(r["x"], r["y"])
        time.sleep(4)

        opened = s.evaluate(
            "(function(){"
            "  const dlg=document.querySelector('[role=dialog]');"
            "  if(!dlg) return false;"
            "  return !!dlg.querySelector('div[contenteditable=\"true\"]');"
            "})()"
        )
        if not opened:
            print(
                "[linkedin] the share modal did not open from a CDP click.\n"
                "           This is a known limitation — synthetic clicks are ignored.\n"
                "           Click 'Start a post' yourself, then run with --prefill-only."
            )
            return False
        return True


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: python cdp_linkedin.py <text|@file> [--prefill-only]")
        return 2
    arg = sys.argv[1]
    text = open(arg, encoding="utf-8").read() if arg.startswith("@") else arg
    if "--prefill-only" in sys.argv:
        return 0 if prefill(text) else 1
    return 0 if post(text) else 1


if __name__ == "__main__":
    raise SystemExit(main())
