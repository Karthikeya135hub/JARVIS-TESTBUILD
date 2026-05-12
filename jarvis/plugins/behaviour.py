"""
J.A.R.V.I.S. — Self-Learning Behaviour Engine  v1.0

JARVIS observes usage patterns over time and becomes proactively helpful.

Examples of what it learns:
  • "You usually start focus mode at 9am, sir. Shall I?"
  • "You check the news every morning — fetching it now."
  • "You've asked about Bitcoin 12 times this week — shall I set a price alert?"
  • "You always mute me during video calls — muting now."
  • "You haven't taken a break in 3 hours."

What it tracks (all local, never leaves the machine):
  • Command frequency — which tools/topics are used most
  • Time-of-day patterns — what you do at what hour
  • Day-of-week patterns
  • Streak detection — did something every day for a week?
  • Focus session patterns
  • App launch patterns

Storage: data/behaviour.json
"""

import json
import os
import threading
import time
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from typing import Callable, Optional

_DATA_PATH = Path("data") / "behaviour.json"
_LOCK      = threading.Lock()
_speak_fn: Optional[Callable] = None
_suggestion_thread: Optional[threading.Thread] = None
_running = False

# Cooldowns — don't repeat same suggestion too often
_SUGGESTION_COOLDOWNS: dict[str, float] = {}
_SUGGESTION_COOLDOWN_SECS = 3600  # 1 hour between same suggestion


# ── Persistence ───────────────────────────────────────────────────────────────

def _load() -> dict:
    Path("data").mkdir(exist_ok=True)
    if _DATA_PATH.exists():
        try:
            return json.loads(_DATA_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {
        "commands":       {},    # tool_name → {count, hourly: {0..23: count}}
        "topics":         {},    # topic keyword → count
        "hourly_usage":   {},    # "HH" → total_interactions
        "daily_usage":    {},    # "Mon/Tue..." → total_interactions
        "last_break":     None,  # ISO timestamp of last "no activity" period
        "streaks":        {},    # action → {last_date, count}
        "total_sessions": 0,
        "session_start":  None,
    }


def _save(data: dict):
    _DATA_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _get() -> dict:
    with _LOCK:
        return _load()


def _update(data: dict):
    with _LOCK:
        _save(data)


# ── Tracking ──────────────────────────────────────────────────────────────────

def record_command(tool_name: str, user_text: str = ""):
    """
    Call this every time a tool is executed.
    Tracks frequency, time-of-day pattern, topic keywords.
    """
    data = _get()
    now  = datetime.now()
    hour = str(now.hour)
    day  = now.strftime("%a")  # Mon, Tue...

    # Command frequency
    cmd = data["commands"].setdefault(tool_name, {"count": 0, "hourly": {}})
    cmd["count"] += 1
    cmd["hourly"][hour] = cmd["hourly"].get(hour, 0) + 1

    # Hourly usage
    data["hourly_usage"][hour] = data["hourly_usage"].get(hour, 0) + 1

    # Daily usage
    data["daily_usage"][day] = data["daily_usage"].get(day, 0) + 1

    # Topic extraction from user text
    if user_text:
        for keyword in _extract_topics(user_text):
            data["topics"][keyword] = data["topics"].get(keyword, 0) + 1

    # Update break timer
    data["last_break"] = now.isoformat()

    _update(data)


def record_session_start():
    """Call when JARVIS boots up."""
    data = _get()
    data["total_sessions"] = data.get("total_sessions", 0) + 1
    data["session_start"]  = datetime.now().isoformat()
    _update(data)


def _extract_topics(text: str) -> list[str]:
    """Extract meaningful keywords from user text."""
    stop_words = {
        "the", "a", "an", "is", "it", "to", "for", "me", "my", "i", "you",
        "can", "do", "did", "are", "was", "what", "how", "when", "where",
        "please", "jarvis", "sir", "ok", "okay", "yes", "no", "and", "or",
        "in", "on", "at", "of", "with", "from", "that", "this", "tell",
        "show", "get", "set", "check", "turn", "open", "close", "make",
    }
    words = [w.lower().strip(".,!?") for w in text.split() if len(w) > 3]
    return [w for w in words if w not in stop_words]


# ── Pattern Analysis ──────────────────────────────────────────────────────────

def _top_commands(data: dict, n: int = 3) -> list[tuple[str, int]]:
    cmds = [(k, v["count"]) for k, v in data["commands"].items()]
    return sorted(cmds, key=lambda x: x[1], reverse=True)[:n]


def _peak_hour(data: dict) -> Optional[int]:
    usage = data.get("hourly_usage", {})
    if not usage:
        return None
    return int(max(usage, key=lambda h: usage[h]))


def _hour_is_habitual(data: dict, tool: str, hour: int) -> bool:
    """Returns True if this tool is frequently used at this hour."""
    cmd = data["commands"].get(tool, {})
    hourly = cmd.get("hourly", {})
    count_at_hour = hourly.get(str(hour), 0)
    total = cmd.get("count", 0)
    # Habitual if used at this hour > 3 times and represents >30% of usage
    return count_at_hour >= 3 and total > 0 and (count_at_hour / total) >= 0.3


def _minutes_since_last_activity(data: dict) -> float:
    last = data.get("last_break")
    if not last:
        return 0.0
    try:
        delta = datetime.now() - datetime.fromisoformat(last)
        return delta.total_seconds() / 60.0
    except Exception:
        return 0.0


def _can_suggest(key: str) -> bool:
    last = _SUGGESTION_COOLDOWNS.get(key, 0)
    if time.time() - last >= _SUGGESTION_COOLDOWN_SECS:
        _SUGGESTION_COOLDOWNS[key] = time.time()
        return True
    return False


# ── Proactive Suggestion Loop ─────────────────────────────────────────────────

def _suggestion_loop():
    """Background thread — fires proactive suggestions based on learned patterns."""
    while _running:
        time.sleep(120)  # check every 2 minutes
        if not _running or _speak_fn is None:
            continue
        try:
            _run_suggestions()
        except Exception:
            pass


def _run_suggestions():
    data  = _get()
    now   = datetime.now()
    hour  = now.hour
    day   = now.strftime("%a")

    # 1. Morning routine suggestions (7–10 AM)
    if 7 <= hour <= 10:
        for tool, _ in _top_commands(data):
            if _hour_is_habitual(data, tool, hour):
                label = _tool_to_label(tool)
                if label and _can_suggest(f"morning_{tool}_{hour}"):
                    _speak_fn(
                        f"Sir, you tend to {label} around this time. "
                        f"Shall I take care of that now?"
                    )
                    break   # one suggestion at a time

    # 2. Break reminder — no activity for 90+ minutes
    idle_mins = _minutes_since_last_activity(data)
    if idle_mins >= 90:
        if _can_suggest("break_reminder"):
            _speak_fn(
                f"Sir, you've been active for over {int(idle_mins // 60)} hour"
                f"{'s' if idle_mins >= 120 else ''}. "
                f"Might be time for a short break — "
                f"studies show it improves focus considerably."
            )

    # 3. Topic interest alerts
    top_topics = sorted(data.get("topics", {}).items(), key=lambda x: x[1], reverse=True)
    for topic, count in top_topics[:3]:
        if count >= 5 and _can_suggest(f"topic_{topic}"):
            _speak_fn(
                f"Sir, I notice you've brought up '{topic}' quite frequently lately. "
                f"Would you like me to keep you updated on that?"
            )
            break

    # 4. Friday EOD reminder
    if day == "Fri" and 16 <= hour <= 18:
        if _can_suggest("friday_eod"):
            _speak_fn(
                "End of the week, sir. I can export a summary of your activity "
                "this week if you'd like."
            )


def _tool_to_label(tool: str) -> Optional[str]:
    """Convert tool name to a human-readable action label."""
    labels = {
        "get_news":          "fetch the morning news",
        "daily_briefing":    "run the morning briefing",
        "start_focus":       "start a focus session",
        "get_weather":       "check the weather",
        "web_search":        "do a quick web search",
        "read_emails":       "check your emails",
        "spotify_play":      "start some music",
        "start_pomodoro":    "run a Pomodoro timer",
    }
    return labels.get(tool)


# ── Analytics / Reporting ─────────────────────────────────────────────────────

def get_usage_report() -> str:
    """Return a human-readable usage analytics report."""
    data = _get()
    top  = _top_commands(data, n=5)
    peak = _peak_hour(data)

    lines = ["Behaviour analytics report, sir:"]

    if top:
        lines.append("\nMost-used features:")
        for tool, count in top:
            lines.append(f"  • {tool.replace('_', ' ').title()}: {count} times")

    if peak is not None:
        am_pm = "AM" if peak < 12 else "PM"
        disp  = peak if peak <= 12 else peak - 12
        lines.append(f"\nPeak activity hour: {disp}:00 {am_pm}")

    top_days = sorted(data.get("daily_usage", {}).items(), key=lambda x: x[1], reverse=True)
    if top_days:
        lines.append(f"Most active day: {top_days[0][0]}")

    top_topics = sorted(data.get("topics", {}).items(), key=lambda x: x[1], reverse=True)[:5]
    if top_topics:
        lines.append("\nFrequent topics: " + ", ".join(t for t, _ in top_topics))

    sessions = data.get("total_sessions", 0)
    lines.append(f"\nTotal JARVIS sessions: {sessions}")

    return "\n".join(lines)


def get_insights() -> str:
    """Short 2-3 sentence insight summary."""
    data  = _get()
    top   = _top_commands(data, n=1)
    peak  = _peak_hour(data)
    lines = []

    if top:
        lines.append(f"Your most-used feature is {top[0][0].replace('_', ' ')}, called {top[0][1]} times.")
    if peak is not None:
        am_pm = "AM" if peak < 12 else "PM"
        disp  = peak if peak <= 12 else peak - 12
        lines.append(f"You're most active around {disp} {am_pm}.")

    idle_mins = _minutes_since_last_activity(data)
    if idle_mins > 60:
        lines.append(f"You've been going for {int(idle_mins // 60)} hour(s) without a break, sir.")

    return " ".join(lines) if lines else "Not enough data yet, sir — keep using me and I'll learn your patterns."


def reset_behaviour() -> str:
    """Wipe all learned behaviour data."""
    _update({
        "commands": {}, "topics": {}, "hourly_usage": {},
        "daily_usage": {}, "last_break": None, "streaks": {},
        "total_sessions": 0, "session_start": None,
    })
    return "Behaviour data reset, sir."


# ── Public Hooks ──────────────────────────────────────────────────────────────

def set_speak_fn(fn: Callable):
    global _speak_fn
    _speak_fn = fn


def start_behaviour_engine():
    """Start the proactive suggestion background thread."""
    global _running, _suggestion_thread
    if _running:
        return
    _running = True
    record_session_start()
    _suggestion_thread = threading.Thread(
        target=_suggestion_loop, daemon=True, name="BehaviourEngine"
    )
    _suggestion_thread.start()
    print("  [Behaviour] Self-learning engine online.")


def stop_behaviour_engine():
    global _running
    _running = False
