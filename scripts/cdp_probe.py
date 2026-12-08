"""
Connectivity probe: is Chrome reachable, and which platforms are logged in?

Usage: python scripts/cdp_probe.py
"""

from __future__ import annotations

from cdp import list_targets
from config import CDP_HTTP

PLATFORMS = {
    "X / Twitter": "x.com",
    "LinkedIn": "linkedin.com",
    "Facebook": "facebook.com",
    "Instagram": "instagram.com",
    "Threads": "threads.net",
    "TikTok": "tiktok.com",
}


def main() -> int:
    print(f"CDP endpoint: {CDP_HTTP}")
    try:
        targets = list_targets()
    except Exception as e:
        print(f"  NOT REACHABLE: {e}")
        print("\nStart Chrome with --remote-debugging-port=9222 and try again.")
        return 1

    print(f"  connected — {len(targets)} page target(s)\n")
    for name, domain in PLATFORMS.items():
        hits = [t for t in targets if domain in (t.get("url") or "").lower()]
        if hits:
            url = hits[0]["url"]
            short = url[:70] + ("…" if len(url) > 70 else "")
            print(f"  [open]  {name:<12} {short}")
        else:
            print(f"  [---]   {name:<12} no tab open")
    print("\nNote: an open tab means Chrome reached the site, not that you are logged in.")
    print("Log in once in this Chrome window; the profile keeps the session.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
