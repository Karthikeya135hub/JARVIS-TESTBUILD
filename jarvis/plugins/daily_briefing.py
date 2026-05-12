"""
J.A.R.V.I.S. — Daily Briefing
Compiles and speaks a complete morning/daily summary:
  time · weather · top news · today's reminders · calendar events

Can be triggered manually ("Jarvis, give me my morning briefing")
or auto-scheduled via schedule_briefing("08:00") called from main.py.
"""

import threading
from datetime import datetime
from typing import Callable, Optional

# Module-level speak function — set by main.py / main_gui.py
_speak_fn: Optional[Callable] = None
_briefing_thread: Optional[threading.Thread] = None
_last_briefing_date: str = ""
_scheduled_time: str = ""


def set_speak_fn(fn: Callable) -> None:
    global _speak_fn
    _speak_fn = fn


def get_briefing(location: str = "") -> str:
    """Compile the full daily briefing text and return it as a string."""
    now  = datetime.now()
    hour = now.hour

    if hour < 12:
        greeting = "Good morning, sir."
    elif hour < 17:
        greeting = "Good afternoon, sir."
    else:
        greeting = "Good evening, sir."

    sections = [
        greeting + " Here is your daily briefing.",
        f"The time is {now.strftime('%I:%M %p')} on {now.strftime('%A, %B %d, %Y')}.",
        "",
    ]

    # ── Weather ───────────────────────────────────────────────────────────────
    try:
        from jarvis.plugins.weather import WeatherPlugin
        weather = WeatherPlugin.get_weather(location)
        sections += ["WEATHER", weather, ""]
    except Exception:
        pass

    # ── Top news headlines ────────────────────────────────────────────────────
    try:
        from jarvis.plugins.news import NewsPlugin
        news = NewsPlugin.get_news("top", 5)
        if "requires" not in news.lower() and "error" not in news.lower():
            sections += ["TOP NEWS", news, ""]
    except Exception:
        pass

    # ── Today's calendar events ───────────────────────────────────────────────
    try:
        from jarvis.plugins.calendar_plugin import CalendarPlugin
        events = CalendarPlugin.get_today_events()
        if "not configured" not in events.lower() and "no events" not in events.lower():
            sections += ["TODAY'S SCHEDULE", events, ""]
    except Exception:
        pass

    # ── Pending reminders ─────────────────────────────────────────────────────
    try:
        from jarvis.plugins.reminders import ReminderPlugin
        reminders = ReminderPlugin.list_reminders()
        if "no pending" not in reminders.lower():
            sections += ["YOUR REMINDERS", reminders, ""]
    except Exception:
        pass

    sections.append("That concludes your briefing, sir. Have a productive day.")
    return "\n".join(sections)


def _auto_briefing_loop(briefing_time: str) -> None:
    """Background thread: speak briefing once per day at the given HH:MM time."""
    global _last_briefing_date
    import time

    try:
        target_hour, target_min = map(int, briefing_time.split(":"))
    except ValueError:
        return

    while True:
        now   = datetime.now()
        today = now.strftime("%Y-%m-%d")
        if (
            now.hour == target_hour
            and now.minute == target_min
            and _last_briefing_date != today
            and _speak_fn
        ):
            _last_briefing_date = today
            text = get_briefing()
            _speak_fn(text)
        time.sleep(30)   # check every 30 seconds


def schedule_briefing(time_str: str = "08:00") -> str:
    """Start the auto-briefing scheduler. Speaks once per day at time_str (HH:MM)."""
    global _briefing_thread, _scheduled_time

    # Validate format
    try:
        hour, minute = map(int, time_str.split(":"))
        if not (0 <= hour <= 23 and 0 <= minute <= 59):
            raise ValueError
        _scheduled_time = f"{hour:02d}:{minute:02d}"
    except ValueError:
        return f"Invalid time format '{time_str}'. Please use HH:MM, e.g. '08:00', sir."

    if _briefing_thread and _briefing_thread.is_alive():
        return (
            f"Daily briefing is already scheduled at {_scheduled_time} every morning, sir."
        )

    _briefing_thread = threading.Thread(
        target=_auto_briefing_loop,
        args=(_scheduled_time,),
        daemon=True,
        name="DailyBriefing",
    )
    _briefing_thread.start()
    return (
        f"Daily briefing scheduled for {_scheduled_time} every morning, sir. "
        "I will wake you up with weather, news, and your schedule."
    )


def get_briefing_status() -> str:
    if _briefing_thread and _briefing_thread.is_alive():
        return f"Daily briefing is active and scheduled for {_scheduled_time} every morning, sir."
    return "No automatic daily briefing is scheduled, sir. Say 'schedule my briefing at 8am' to set one up."
