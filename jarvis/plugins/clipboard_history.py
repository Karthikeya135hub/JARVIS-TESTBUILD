"""
J.A.R.V.I.S. — Clipboard History
Monitors clipboard every 2 seconds and keeps a rolling history of the last 50 items.
Starts automatically in a daemon thread when start_monitoring() is called.

Usage:
  "Jarvis, what did I copy earlier?"
  "Show my clipboard history"
  "Search clipboard for password"
  "Clear clipboard history"
"""

import subprocess
import threading
import time
from collections import deque
from datetime import datetime
from typing import Optional

_history:     deque      = deque(maxlen=50)
_last_clip:   str        = ""
_monitoring:  bool       = False
_lock                    = threading.Lock()


# ── Clipboard read (PowerShell) ───────────────────────────────────────────────

def _get_clip() -> str:
    try:
        r = subprocess.run(
            ["powershell", "-NoProfile", "-Command", "Get-Clipboard"],
            capture_output=True, text=True, timeout=3,
        )
        return r.stdout.strip()
    except Exception:
        return ""


# ── Background monitor ────────────────────────────────────────────────────────

def _monitor_loop() -> None:
    global _last_clip
    while True:
        try:
            clip = _get_clip()
            if clip and clip != _last_clip:
                _last_clip = clip
                entry = {
                    "text":    clip,
                    "time":    datetime.now().strftime("%H:%M:%S"),
                    "preview": clip[:80].replace("\n", " "),
                    "length":  len(clip),
                }
                with _lock:
                    _history.appendleft(entry)
        except Exception:
            pass
        time.sleep(2)


def start_monitoring() -> None:
    """Start clipboard monitoring in background (idempotent)."""
    global _monitoring
    if _monitoring:
        return
    _monitoring = True
    threading.Thread(target=_monitor_loop, daemon=True, name="ClipboardHistory").start()


# ── Public API ────────────────────────────────────────────────────────────────

def get_history(count: int = 10) -> str:
    with _lock:
        items = list(_history)
    if not items:
        return "No clipboard history yet, sir. Copy something first."
    count = min(count, len(items))
    lines = [f"Last {count} clipboard entries:"]
    for i, item in enumerate(items[:count], 1):
        preview = item["preview"]
        if item["length"] > 80:
            preview += "…"
        lines.append(f"{i}. [{item['time']}] {preview}")
    return "\n".join(lines)


def search_history(keyword: str) -> str:
    keyword = keyword.lower().strip()
    with _lock:
        matches = [e for e in _history if keyword in e["text"].lower()]
    if not matches:
        return f"Nothing in clipboard history matching '{keyword}', sir."
    lines = [f"Found {len(matches)} match(es) for '{keyword}':"]
    for item in matches[:5]:
        preview = item["preview"]
        if item["length"] > 80:
            preview += "…"
        lines.append(f"  [{item['time']}] {preview}")
    return "\n".join(lines)


def clear_history() -> str:
    with _lock:
        _history.clear()
    return "Clipboard history cleared, sir."
