"""
J.A.R.V.I.S. — Reminder & Timer Plugin
Jarvis speaks reminders aloud at the right time — no button needed.

Supports:
  • "Remind me in 30 minutes to drink water"
  • "Remind me at 3:00 PM to call mum"
  • "Set a 25 minute timer"
"""

import threading
import time
from datetime import datetime, timedelta
from typing import Callable, Optional


# ── Module-level state (singleton pattern) ─────────────────────────────────────

_speak_fn: Optional[Callable[[str], None]] = None
_reminders: list = []
_lock = threading.Lock()
_thread_started = False


def set_speak_fn(fn: Callable[[str], None]):
    """Called at boot from main.py/main_gui.py to wire in TTS."""
    global _speak_fn, _thread_started
    _speak_fn = fn
    if not _thread_started:
        _thread_started = True
        threading.Thread(target=_reminder_loop, daemon=True, name="ReminderThread").start()
        print("  [Reminders] Reminder engine online.")


def _reminder_loop():
    """Background thread — checks every 20 seconds for due reminders."""
    while True:
        time.sleep(20)
        now = datetime.now()
        with _lock:
            due = [r for r in _reminders if r["fire_at"] <= now]
            for r in due:
                _reminders.remove(r)
        for r in due:
            if _speak_fn:
                _speak_fn(f"Sir, reminder: {r['message']}")


def _parse_when(when: str) -> datetime:
    """Parse natural time expressions into a datetime."""
    when = when.lower().strip()
    now  = datetime.now()

    if when.startswith("in "):
        parts  = when.split()
        amount = int(parts[1])
        unit   = parts[2] if len(parts) > 2 else "minutes"
        if "hour"   in unit: return now + timedelta(hours=amount)
        if "second" in unit: return now + timedelta(seconds=amount)
        return now + timedelta(minutes=amount)

    if when.startswith("at "):
        time_str = when[3:].strip()
        for fmt in ["%I:%M %p", "%H:%M", "%I %p", "%I:%M%p", "%I%p"]:
            try:
                t      = datetime.strptime(time_str, fmt)
                fire   = now.replace(hour=t.hour, minute=t.minute, second=0, microsecond=0)
                if fire <= now:
                    fire += timedelta(days=1)
                return fire
            except ValueError:
                continue

    # Bare number → treat as minutes
    try:
        return now + timedelta(minutes=int(when.split()[0]))
    except Exception:
        raise ValueError(f"Cannot parse time expression: '{when}'")


# ── Plugin class ──────────────────────────────────────────────────────────────

class ReminderPlugin:

    @staticmethod
    def set_reminder(message: str, when: str) -> str:
        """Set a reminder that Jarvis will speak at the given time."""
        global _thread_started
        try:
            fire_at = _parse_when(when)
            with _lock:
                _reminders.append({"message": message, "fire_at": fire_at})
            if not _thread_started:
                _thread_started = True
                threading.Thread(target=_reminder_loop, daemon=True, name="ReminderThread").start()
            time_str = fire_at.strftime("%I:%M %p")
            return f"Reminder set for {time_str}: '{message}', sir."
        except Exception as e:
            return f"Could not set reminder: {e}"

    @staticmethod
    def set_timer(duration_minutes: int, label: str = "Timer") -> str:
        """Countdown timer — speaks when it expires."""
        global _thread_started
        fire_at = datetime.now() + timedelta(minutes=duration_minutes)
        with _lock:
            _reminders.append({"message": f"{label} complete — {duration_minutes} minutes are up.", "fire_at": fire_at})
        if not _thread_started:
            _thread_started = True
            threading.Thread(target=_reminder_loop, daemon=True, name="ReminderThread").start()
        return f"{duration_minutes}-minute timer set, sir. I'll let you know when it's up."

    @staticmethod
    def list_reminders() -> str:
        """List all pending reminders."""
        with _lock:
            pending = list(_reminders)
        if not pending:
            return "No pending reminders, sir."
        lines = [f"• {r['fire_at'].strftime('%I:%M %p')} — {r['message']}" for r in pending]
        return "Pending reminders:\n" + "\n".join(lines)

    @staticmethod
    def cancel_reminder(keyword: str) -> str:
        """Cancel reminders matching a keyword."""
        with _lock:
            before    = len(_reminders)
            to_remove = [r for r in _reminders if keyword.lower() in r["message"].lower()]
            for r in to_remove:
                _reminders.remove(r)
            removed = before - len(_reminders)
        if removed:
            return f"Cancelled {removed} reminder(s) matching '{keyword}', sir."
        return f"No reminders found matching '{keyword}', sir."
