"""
X (Twitter) publishing via CDP.

X's compose editor is a plain <textarea aria-label="What's happening?"> (not
Lexical). X counts every URL as a flat 23 characters regardless of length.

Anti-bot note: X frequently swallows programmatic clicks on the Post button.
Two strategies are provided:
  1. `prefill()` — fill the composer perfectly and leave the final click to a
     human (one click). Most reliable.
  2. `post()` — prefill then dispatch a trusted CDP mouse click. Works sometimes;
     verify by checking the composer emptied.

Never re-click Post blindly: a duplicate click can double-post or trip limits.
"""

from __future__ import annotations

import sys
import time

from cdp import Session, find_page, rect_of

COMPOSE_URL = "https://x.com/compose/post"

# X counts all URLs as this fixed width.
URL_WEIGHT = 23


def effective_length(text: str) -> int:
    """Approximate X's weighted character count (URLs count as 23)."""
    import re

    urls = re.findall(r"https?://\S+", text)
    stripped = re.sub(r"https?://\S+", "", text)
    return len(stripped) + URL_WEIGHT * len(urls)


def prefill(text: str) -> bool:
    """Open the compose dialog and insert `text`, scoped to the dialog only."""
    tgt = find_page("x.com") or find_page("twitter.com")
    if not tgt:
        raise RuntimeError("No X tab found in the CDP browser")

    with Session(target=tgt) as s:
        s.send("Page.navigate", {"url": COMPOSE_URL})
        time.sleep(3.5)
        inserted = s.evaluate(
            "(function(t){"
            "  const dlg=document.querySelector('[role=dialog]')||document;"
            "  const tas=[...dlg.querySelectorAll('textarea')]"
            "    .filter(e=>/happening/i.test(e.getAttribute('aria-label')||''));"
            "  const ta=tas[tas.length-1];"
            "  if(!ta) return -1;"
            "  const setter=Object.getOwnPropertyDescriptor("
            "    window.HTMLTextAreaElement.prototype,'value').set;"
            "  setter.call(ta,t);"
            "  ta.dispatchEvent(new Event('input',{bubbles:true}));"
            "  return ta.value.length;"
            "})(" + repr(text) + ")"
        )
        print(f"[x] prefilled {inserted} chars (weighted ~{effective_length(text)})")
        return inserted > 0


def post(text: str) -> bool:
    """Prefill, then attempt a trusted CDP click on Post. Verify afterwards."""
    if not prefill(text):
        return False

    tgt = find_page("x.com") or find_page("twitter.com")
    with Session(target=tgt) as s:
        r = s.evaluate(
            "(function(){"
            "  const btn=[...document.querySelectorAll('[data-testid=tweetButton]')]"
            "    .find(b=>b.getBoundingClientRect().width>0);"
            "  if(!btn) return null;"
            "  const b=btn.getBoundingClientRect();"
            "  return {x:b.x+b.width/2,y:b.y+b.height/2};"
            "})()"
        )
        if not r:
            print("[x] Post button not found")
            return False
        s.click_at(r["x"], r["y"])
        time.sleep(4)

        # Verify: composer should be gone/empty on success.
        still_open = s.evaluate(
            "(function(){"
            "  const dlg=document.querySelector('[role=dialog]');"
            "  if(!dlg) return false;"
            "  const ta=[...dlg.querySelectorAll('textarea')]"
            "    .find(e=>/happening/i.test(e.getAttribute('aria-label')||''));"
            "  return !!(ta && ta.value.trim().length);"
            "})()"
        )
        if still_open:
            print("[x] UNCONFIRMED — composer still has text; hand the click to a human")
            return False
        print("[x] composer cleared — post accepted")
        return True


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: python cdp_x.py <text|@file> [--prefill-only]")
        return 2
    arg = sys.argv[1]
    text = open(arg, encoding="utf-8").read() if arg.startswith("@") else arg
    if "--prefill-only" in sys.argv:
        return 0 if prefill(text) else 1
    return 0 if post(text) else 1


if __name__ == "__main__":
    raise SystemExit(main())
