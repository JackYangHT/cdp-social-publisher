"""
Minimal Chrome DevTools Protocol (CDP) client over WebSocket.

Connects to an already-running Chrome started with --remote-debugging-port.
No Selenium, no Playwright, no driver binary — just a WebSocket.

IMPORTANT: start Chrome yourself; this module never launches or kills browsers.

    chrome --remote-debugging-port=9222 --user-data-dir=/path/to/profile
"""

from __future__ import annotations

import json
import time
from typing import Any

import requests
import websocket  # provided by the `websocket-client` package

from config import CDP_HTTP


class CDPError(RuntimeError):
    pass


def list_targets() -> list[dict[str, Any]]:
    """Return all debuggable page targets, or raise if Chrome isn't reachable."""
    try:
        r = requests.get(f"{CDP_HTTP}/json", timeout=5)
        r.raise_for_status()
        return [t for t in r.json() if t.get("type") == "page"]
    except requests.RequestException as e:
        raise CDPError(
            f"Chrome not reachable at {CDP_HTTP}. Start it with "
            f"--remote-debugging-port first. ({e})"
        ) from e


def find_page(substring: str) -> dict[str, Any] | None:
    """Find the first page whose URL contains `substring` (case-insensitive)."""
    s = substring.lower()
    for t in list_targets():
        if s in (t.get("url") or "").lower():
            return t
    return None


def activate(target_id: str) -> None:
    """Bring a tab to the foreground."""
    try:
        requests.get(f"{CDP_HTTP}/json/activate/{target_id}", timeout=5)
    except requests.RequestException:
        pass


class Session:
    """A CDP session bound to one page target."""

    def __init__(self, target: dict[str, Any] | None = None, *, url_match: str = ""):
        if target is None:
            target = find_page(url_match) if url_match else None
        if target is None:
            raise CDPError(f"No matching page target (url_match={url_match!r})")
        self.target = target
        self._id = 0
        self.ws = websocket.create_connection(
            target["webSocketDebuggerUrl"], timeout=15, max_size=None
        )

    # -- low level ---------------------------------------------------------
    def send(self, method: str, params: dict | None = None) -> dict:
        self._id += 1
        msg_id = self._id
        self.ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
        deadline = time.time() + 15
        while time.time() < deadline:
            raw = self.ws.recv()
            data = json.loads(raw)
            if data.get("id") == msg_id:
                if "error" in data:
                    raise CDPError(f"{method}: {data['error']}")
                return data.get("result", {})
        raise CDPError(f"{method}: timed out")

    def evaluate(self, expression: str, *, await_promise: bool = False) -> Any:
        res = self.send(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": await_promise,
            },
        )
        return res.get("result", {}).get("value")

    # -- input -------------------------------------------------------------
    def click_at(self, x: float, y: float, *, button: str = "left") -> None:
        """Trusted mouse click at viewport coordinates."""
        for t in ("mousePressed", "mouseReleased"):
            self.send(
                "Input.dispatchMouseEvent",
                {
                    "type": t,
                    "x": x,
                    "y": y,
                    "button": button,
                    "clickCount": 1,
                },
            )
            time.sleep(0.05)

    def key(self, key_code: str, *, code: str = "", text: str = "") -> None:
        """
        Trusted keyboard event. Some sites' anti-bot filters ignore synthetic
        clicks but accept keyboard events — this is often the way through.
        """
        base = {"key": key_code, "code": code or key_code, "windowsVirtualKeyCode": 0}
        self.send("Input.dispatchKeyEvent", {"type": "keyDown", **base})
        self.send("Input.dispatchKeyEvent", {"type": "keyUp", **base})

    def press_enter(self) -> None:
        self.send(
            "Input.dispatchKeyEvent",
            {"type": "rawKeyDown", "key": "Enter", "code": "Enter",
             "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13},
        )
        self.send(
            "Input.dispatchKeyEvent",
            {"type": "char", "key": "Enter", "text": "\r",
             "unmodifiedText": "\r"},
        )
        self.send(
            "Input.dispatchKeyEvent",
            {"type": "keyUp", "key": "Enter", "code": "Enter",
             "windowsVirtualKeyCode": 13, "nativeVirtualKeyCode": 13},
        )

    def type_text(self, text: str) -> None:
        for ch in text:
            self.send("Input.dispatchKeyEvent",
                      {"type": "keyDown", "text": ch, "unmodifiedText": ch})
            self.send("Input.dispatchKeyEvent",
                      {"type": "keyUp", "text": ch, "unmodifiedText": ch})

    def set_file_input(self, selector: str, paths: list[str]) -> None:
        """Set files on a hidden <input type=file> without opening a dialog."""
        doc = self.send("DOM.getDocument", {"depth": -1})
        node = self.send(
            "DOM.querySelector",
            {"nodeId": doc["root"]["nodeId"], "selector": selector},
        )
        node_id = node.get("nodeId")
        if not node_id:
            raise CDPError(f"file input not found: {selector}")
        self.send("DOM.setFileInputFiles", {"files": paths, "nodeId": node_id})

    def close(self) -> None:
        try:
            self.ws.close()
        except Exception:
            pass

    def __enter__(self) -> "Session":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def rect_of(selector: str, *, url_match: str = "") -> dict | None:
    """
    Return {x, y, w, h} centre of the first element matching `selector`,
    read from the live page (no coordinate guessing).
    """
    with Session(url_match=url_match) as s:
        return s.evaluate(
            "(function(){"
            f"  const el=document.querySelector({json.dumps(selector)});"
            "  if(!el) return null;"
            "  const r=el.getBoundingClientRect();"
            "  return {x:r.x+r.width/2, y:r.y+r.height/2, w:r.width, h:r.height};"
            "})()"
        )
