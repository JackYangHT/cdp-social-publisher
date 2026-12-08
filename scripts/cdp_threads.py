"""
Threads post publishing via CDP.

STATUS: PARTIALLY VERIFIED — READ THIS BEFORE TRUSTING IT
=========================================================
What IS verified (checked against a live, logged-in Threads session):
  * The composer trigger exists and is findable on the home feed: a
    div[role=button] whose aria-label is
        "Empty text field. Type to compose a new post."
    Observed at approximately y=96-114 on a 603px-tall viewport.
  * A "Post" div[role=button] sits beside it, disabled until text exists.

What is NOT verified:
  * Clicking that trigger with a CDP-synthesised click did NOT open the
    composer in testing. The element is found and clicked; no editor appears.
    Threads (Meta) appears to ignore synthetic clicks the same way X does.
  * Because the composer never opened, the editor's real structure could not
    be observed. Threads uses a Lexical editor (Meta's rich-text framework);
    `Input.insertText` is the method that works on Lexical, and that is what
    this script uses. Treat it as UNCONFIRMED.

Recommended path:
  1. Open the composer yourself (one hand click on the "What's new?" box).
  2. Run this script with `--prefill-only` to insert the text.
  3. Click Post yourself.

This mirrors the only reliable flow found for X: prefill, then one hand click.
Do NOT report a Threads post as published on the strength of this script
alone — check the profile.
"""

from __future__ import annotations

import sys
import time

from cdp import Session, find_page

HOME_URL = "https://www.threads.com/"

# Verified: the inline composer trigger on the home feed.
COMPOSER_ARIA = "Empty text field. Type to compose a new post."

# After the composer is open, the editable is Threads' Lexical editor.
# UNCONFIRMED — the composer could not be opened programmatically.
EDITOR_SELECTOR = '[contenteditable="true"], [data-lexical-editor]'


def prefill(text: str) -> bool:
    """
    Insert `text` into the Threads composer. Assumes the composer is ALREADY
    OPEN (hand-click the "What's new?" box first).

    Uses `Input.insertText`, which is the method that works with Lexical
    editors — setting .value or .innerHTML does not.
    """
    tgt = find_page("threads.com")
    if not tgt:
        raise RuntimeError("No Threads tab found in the CDP browser")

    with Session(target=tgt) as s:
        # Focus the editor first, then insert at the caret.
        focused = s.evaluate(
            "(function(){"
            f"  const ed=document.querySelector('[role=dialog] {EDITOR_SELECTOR}')"
            f"       || document.querySelector('{EDITOR_SELECTOR}');"
            "  if(!ed) return false;"
            "  ed.focus();"
            "  return true;"
            "})()"
        )
        if not focused:
            print("[threads] composer editor not found — is the composer open?")
            print("          click the \"What's new?\" box yourself, then re-run.")
            return False

        # insertText respects the editor's own input pipeline (required for Lexical).
        s.send("Input.insertText", {"text": text})
        time.sleep(1.5)

        n = s.evaluate(
            "(function(){"
            f"  const ed=document.querySelector('{EDITOR_SELECTOR}');"
            "  return ed ? (ed.innerText||'').length : -1;"
            "})()"
        )
        if n is None or n <= 0:
            print("[threads] text did not land in the editor")
            return False
        print(f"[threads] prefilled {n} chars into the composer")
        return True


def post(text: str) -> bool:
    """
    Attempt to open the composer, insert text, and click Post.

    Returns True ONLY on a positive success signature. Any uncertainty
    returns False — this script never claims a post it did not confirm.
    """
    if not _open_composer():
        return False
    if not prefill(text):
        return False

    tgt = find_page("threads.com")
    with Session(target=tgt) as s:
        r = s.evaluate(
            "(function(){"
            "  const scopes=[document.querySelector('[role=dialog]'),document];"
            "  for(const sc of scopes){"
            "    if(!sc) continue;"
            "    const btn=[...sc.querySelectorAll('div[role=button],button')]"
            "      .find(b=>/^post$/i.test((b.textContent||'').trim())"
            "             && b.getBoundingClientRect().width>0);"
            "    if(!btn) continue;"
            "    const b=btn.getBoundingClientRect();"
            "    return {x:b.x+b.width/2,y:b.y+b.height/2,"
            "            dis:btn.getAttribute('aria-disabled')||'no'};"
            "  }"
            "  return null;"
            "})()"
        )
        if not r:
            print("[threads] Post button not found")
            return False
        if r.get("dis") == "true":
            print("[threads] Post button is disabled — text may be empty or too long")
            return False

        s.click_at(r["x"], r["y"])
        time.sleep(5)

        # Verify: the composer should no longer hold the text.
        left = s.evaluate(
            "(function(){"
            f"  const ed=document.querySelector('{EDITOR_SELECTOR}');"
            "  if(!ed) return 0;"
            "  return (ed.innerText||'').trim().length;"
            "})()"
        )
        if left:
            print("[threads] UNCONFIRMED — composer still has text; post did not land")
            return False
        print("[threads] composer cleared — post accepted")
        return True


def _open_composer() -> bool:
    """Click the composer trigger. Returns False if the composer won't open."""
    tgt = find_page("threads.com")
    if not tgt:
        raise RuntimeError("No Threads tab found in the CDP browser")

    with Session(target=tgt) as s:
        s.send("Page.navigate", {"url": HOME_URL})
        time.sleep(6)
        s.evaluate("window.scrollTo(0,0)")
        time.sleep(0.5)

        r = s.evaluate(
            "(function(a){"
            "  const el=[...document.querySelectorAll('[role=button],button,div')]"
            "    .find(e=>(e.getAttribute('aria-label')||'')===a);"
            "  if(!el) return null;"
            "  const b=el.getBoundingClientRect();"
            "  if(!b.width) return null;"
            "  return {x:b.x+b.width/2,y:b.y+b.height/2};"
            "})(" + repr(COMPOSER_ARIA) + ")"
        )
        if not r:
            print("[threads] composer trigger not found")
            return False

        s.click_at(r["x"], r["y"])
        time.sleep(3)

        opened = s.evaluate(
            "(function(){"
            f"  return !!document.querySelector('{EDITOR_SELECTOR}');"
            "})()"
        )
        if not opened:
            print(
                "[threads] the composer did not open from a CDP click.\n"
                "          This is a known limitation — synthetic clicks are ignored.\n"
                "          Click the \"What's new?\" box yourself, then run --prefill-only."
            )
            return False
        return True


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: python cdp_threads.py <text|@file> [--prefill-only]")
        return 2
    arg = sys.argv[1]
    text = open(arg, encoding="utf-8").read() if arg.startswith("@") else arg
    if "--prefill-only" in sys.argv:
        return 0 if prefill(text) else 1
    return 0 if post(text) else 1


if __name__ == "__main__":
    raise SystemExit(main())
