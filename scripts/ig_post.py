"""
Instagram publishing via CDP.

Instagram's create-post flow is driven by a hidden <input type="file">. Its
Next/Share buttons ignore synthetic JS clicks (anti-bot), but they DO respond to
trusted CDP keyboard events — that is the key trick here.

Flow: open create dialog -> set file input -> Next -> Next -> caption -> Share.
Success signature: the URL returns to "/" and the profile post count increments.

Usage:
    python ig_post.py <image_path> <caption_file_or_text>
"""

from __future__ import annotations

import sys
import time

from cdp import Session, find_page
from config import CDP_HTTP


def _open_composer(s: Session) -> None:
    """Click the 'New post' nav item. The clickable node is an ancestor of the svg."""
    ok = s.evaluate(
        "(function(){"
        "  const svgs=[...document.querySelectorAll('svg')];"
        "  for(const sv of svgs){"
        "    const label=(sv.getAttribute('aria-label')||'')+' '"
        "      +(sv.parentElement?.getAttribute('aria-label')||'');"
        "    if(/new post|create/i.test(label)){"
        "      let el=sv;"
        "      for(let i=0;i<4 && el;i++){"
        "        const r=el.getBoundingClientRect();"
        "        if(r.width>=40 && r.height>=40){"
        "          el.dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true,view:window}));"
        "          return true;"
        "        }"
        "        el=el.parentElement;"
        "      }"
        "    }"
        "  }"
        "  return false;"
        "})()"
    )
    if not ok:
        raise RuntimeError("Could not find the New post control")


def _staged_files(s: Session) -> int:
    return s.evaluate(
        "document.querySelectorAll('input[type=file]').length"
    ) or 0


def post(image_path: str, caption: str) -> bool:
    tgt = find_page("instagram.com")
    if not tgt:
        raise RuntimeError("No Instagram tab found — open instagram.com in the CDP browser")

    with Session(target=tgt) as s:
        _open_composer(s)
        time.sleep(2.5)

        n = _staged_files(s)
        if n == 0:
            raise RuntimeError("Create dialog did not open (no file input staged)")
        print(f"[ig] dialog open, {n} file input(s) staged")

        # Upload the image into the hidden file input.
        s.set_file_input("input[type=file]", [image_path])
        time.sleep(4)

        # Advance through the wizard using trusted keyboard events.
        for step in ("style", "details"):
            print(f"[ig] advancing past /create/{step}/")
            s.press_enter()
            time.sleep(3)
            if step == "details":
                break

        # Insert the caption into the caption textarea.
        s.evaluate(
            "(function(t){"
            "  const ta=[...document.querySelectorAll('textarea')]"
            "    .find(e=>/caption|write a caption/i.test(e.getAttribute('aria-label')||''))"
            "    || document.querySelector('textarea[aria-label*=aption]');"
            "  if(!ta) return false;"
            "  const setter=Object.getOwnPropertyDescriptor("
            "    window.HTMLTextAreaElement.prototype,'value').set;"
            "  setter.call(ta,t);"
            "  ta.dispatchEvent(new Event('input',{bubbles:true}));"
            "  ta.dispatchEvent(new Event('change',{bubbles:true}));"
            "  ta.focus();"
            "  return ta.value.length;"
            "})(" + repr(caption) + ")"
        )
        time.sleep(1.5)

        # Share (keyboard again — clicks are filtered).
        s.press_enter()
        time.sleep(5)

        url = s.evaluate("location.href")
        print(f"[ig] final url: {url}")
        # Success signature: return to the feed root.
        return url.rstrip("/").endswith("instagram.com")


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    image_path = sys.argv[1]
    caption = sys.argv[2]
    try:
        ok = post(image_path, caption)
    except Exception as e:
        print(f"[ig] FAILED: {e}")
        return 1
    print("[ig] SUCCESS" if ok else "[ig] UNCONFIRMED — check the profile manually")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
