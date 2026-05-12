"""
J.A.R.V.I.S. — Focus Mode
When activated, monitors the active window every 30 seconds.
If a distracting app/site is detected for 10+ consecutive minutes,
Jarvis speaks a personalised reminder to get back to work.

Distraction detection (Windows):
  • Process name  — Steam, Epic Games, gaming clients, etc.
  • Window title  — YouTube, Twitter, Reddit, Netflix, etc. in browser title bar
"""

import ctypes
import threading
import time
from typing import Callable, Optional

import psutil

# ── Distraction Database ──────────────────────────────────────────────────────

# Process names that are always distracting (games, launchers)
DISTRACTION_PROCS: set[str] = {
    "steam.exe",
    "steamwebhelper.exe",
    "epicgameslauncher.exe",
    "robloxplayerbeta.exe",
    "robloxstudio.exe",
    "leagueclient.exe",
    "leagueclientux.exe",
    "valorant.exe",
    "minecraft.exe",
    "javaw.exe",            # Minecraft Java
    "gta5.exe",
    "cyberpunk2077.exe",
    "csgo.exe",
    "cs2.exe",
    "overwatch.exe",
    "fortnite.exe",
    "battlenet.exe",
}

# Keywords in the active window title that signal distraction
DISTRACTION_TITLE_KEYWORDS: list[str] = [
    "youtube",
    "twitter",
    " x.com",
    "instagram",
    "reddit",
    "tiktok",
    "facebook",
    "netflix",
    "twitch.tv",
    "snapchat",
    "9gag",
    "buzzfeed",
    "pinterest",
    "tumblr",
    "vinesauce",
    "kick.com",
    "reels",
    "shorts",
]

# ── Reminder Messages (random + progressively firm) ─────────────────────────

REMINDERS: list[str] = [
    "Sir, you've been off-task for over ten minutes. Your {task} is still waiting.",
    "Pardon me, sir — I notice you've drifted. {task} was the priority, if you recall.",
    "Sir. {task}. That is the mission. Distractions can wait.",
    "With respect, sir, ten minutes away from {task} is ten minutes closer to deadline.",
    "I hate to interrupt, sir, but the {task} won't complete itself. Shall we get back on track?",
    "Sir, if I may — you appear to have found something more entertaining than {task}. "
    "I suggest a return to the objective.",
    "Alert: distraction window exceeded. {task} mode re-engagement recommended, sir.",
]

# ── Module-level state ────────────────────────────────────────────────────────

_speak_fn: Optional[Callable[[str], None]] = None
_active:   threading.Event                 = threading.Event()
_task:     str                             = "work"
_thread:   Optional[threading.Thread]     = None
_lock:     threading.Lock                 = threading.Lock()

# Tuning
CHECK_INTERVAL_SECS  = 30     # how often to poll
DISTRACTION_MINS     = 10     # minutes of distraction before reminder
COOLDOWN_SECS        = 900    # 15 minutes between repeat reminders


# ── Public API ────────────────────────────────────────────────────────────────

def set_speak_fn(fn: Callable[[str], None]) -> None:
    """Wire in the TTS speak function — call from main once pipeline is ready."""
    global _speak_fn
    _speak_fn = fn


def start_focus(task: str = "work/study") -> str:
    """Activate focus mode for the given task label."""
    global _thread, _task
    with _lock:
        _task = task.strip() or "work"
        _active.set()
        if _thread is None or not _thread.is_alive():
            _thread = threading.Thread(
                target=_monitor_loop, daemon=True, name="FocusMonitor"
            )
            _thread.start()
    return (
        f"Focus mode activated for {_task}, sir. "
        f"I'll be watching. Any distraction lasting over ten minutes and I'll remind you."
    )


def stop_focus() -> str:
    """Deactivate focus mode."""
    _active.clear()
    return (
        "Focus mode deactivated, sir. Monitoring paused. "
        "You're free to browse at your leisure."
    )


def get_focus_status() -> str:
    """Return current focus mode status."""
    if _active.is_set():
        return f"Focus mode is active — currently guarding your {_task} session, sir."
    return "Focus mode is inactive, sir."


# ── Detection ─────────────────────────────────────────────────────────────────

def _get_foreground_title() -> str:
    """Return the active window title in lower-case (Windows only)."""
    try:
        hwnd   = ctypes.windll.user32.GetForegroundWindow()
        length = ctypes.windll.user32.GetWindowTextLengthW(hwnd) + 1
        buf    = ctypes.create_unicode_buffer(length)
        ctypes.windll.user32.GetWindowTextW(hwnd, buf, length)
        return buf.value.lower()
    except Exception:
        return ""


def _is_distracted() -> bool:
    """Return True if the user appears to be on a distracting app or site."""
    # Check process names
    try:
        for proc in psutil.process_iter(["name"]):
            name = (proc.info["name"] or "").lower()
            if name in DISTRACTION_PROCS:
                return True
    except Exception:
        pass

    # Check active window title for browser tabs on distracting sites
    title = _get_foreground_title()
    for kw in DISTRACTION_TITLE_KEYWORDS:
        if kw in title:
            return True

    return False


# ── Monitor Loop ──────────────────────────────────────────────────────────────

def _monitor_loop() -> None:
    distract_since: Optional[float] = None
    last_reminded:  float           = 0.0
    reminder_idx:   int             = 0

    while True:
        _active.wait()                          # block while inactive
        time.sleep(CHECK_INTERVAL_SECS)

        if not _active.is_set():
            distract_since = None               # reset when turned off
            continue

        if _is_distracted():
            if distract_since is None:
                distract_since = time.time()
            elif (time.time() - distract_since) >= (DISTRACTION_MINS * 60):
                now = time.time()
                if (now - last_reminded) >= COOLDOWN_SECS:
                    _fire_reminder(reminder_idx)
                    reminder_idx   += 1
                    last_reminded   = now
                    distract_since  = None      # reset after each reminder
        else:
            distract_since = None               # back on track — reset timer


def _fire_reminder(idx: int) -> None:
    if _speak_fn is None:
        return
    template = REMINDERS[idx % len(REMINDERS)]
    msg      = template.format(task=_task)
    _speak_fn(msg)
