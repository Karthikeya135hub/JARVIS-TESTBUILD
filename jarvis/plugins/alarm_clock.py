"""
J.A.R.V.I.S. — Alarm Clock
Repeating daily/weekday/weekend alarms with voice alerts.
Different from reminders: alarms fire every day at the same time.

Usage:
  "Set my alarm for 7am every weekday"
  "Set an alarm for 6:30 AM daily, label: morning"
  "List my alarms"
  "Cancel alarm 1"
"""

import json
import os
import threading
import time
from datetime import datetime
from typing import Callable, Optional

_ALARMS_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "data", "alarms.json",
)

_speak_fn: Optional[Callable] = None
_lock     = threading.Lock()
_started  = False

# ── Day helpers ───────────────────────────────────────────────────────────────

_DAY_MAP = {
    "mon": 0, "monday": 0,
    "tue": 1, "tuesday": 1,
    "wed": 2, "wednesday": 2,
    "thu": 3, "thursday": 3,
    "fri": 4, "friday": 4,
    "sat": 5, "saturday": 5,
    "sun": 6, "sunday": 6,
}
_DAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def _parse_days(days_str: str) -> list:
    s = days_str.lower().strip()
    if s in ("daily", "every day", "all", "everyday"):
        return list(range(7))
    if s in ("weekdays", "weekday", "work days", "workdays", "work week"):
        return [0, 1, 2, 3, 4]
    if s in ("weekends", "weekend"):
        return [5, 6]
    result = []
    for part in s.replace(" ", "").split(","):
        if part in _DAY_MAP:
            result.append(_DAY_MAP[part])
    return result if result else list(range(7))


# ── Persistence ───────────────────────────────────────────────────────────────

def _load() -> list:
    try:
        if os.path.exists(_ALARMS_PATH):
            with open(_ALARMS_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return []


def _save(alarms: list) -> None:
    os.makedirs(os.path.dirname(_ALARMS_PATH), exist_ok=True)
    with open(_ALARMS_PATH, "w", encoding="utf-8") as f:
        json.dump(alarms, f, indent=2)


_alarms: list = _load()


# ── Public API ────────────────────────────────────────────────────────────────

def set_speak_fn(fn: Callable) -> None:
    global _speak_fn
    _speak_fn = fn


def set_alarm(time_str: str, label: str = "", days: str = "daily") -> str:
    """Add a repeating alarm. time_str: '07:30' or '7:30 AM'."""
    import re
    m = re.match(r"(\d{1,2}):(\d{2})\s*(AM|PM)?", time_str.strip().upper())
    if not m:
        # Try bare hour: "7am", "7 am"
        m2 = re.match(r"(\d{1,2})\s*(AM|PM)", time_str.strip().upper())
        if m2:
            h, ampm = int(m2.group(1)), m2.group(2)
            mn = 0
        else:
            return f"Could not parse time '{time_str}'. Use '07:30' or '7:30 AM', sir."
    else:
        h, mn, ampm = int(m.group(1)), int(m.group(2)), m.group(3)

    if ampm == "PM" and h < 12:
        h += 12
    if ampm == "AM" and h == 12:
        h = 0
    if not (0 <= h <= 23 and 0 <= mn <= 59):
        return f"Invalid time '{time_str}', sir."

    day_nums  = _parse_days(days)
    day_label = days if days.lower() in ("daily", "weekdays", "weekends") else "selected days"
    alarm_label = label.strip() or f"Alarm {h:02d}:{mn:02d}"

    alarm = {
        "hour":       h,
        "minute":     mn,
        "label":      alarm_label,
        "days":       day_nums,
        "enabled":    True,
        "last_fired": "",
    }

    with _lock:
        _alarms.append(alarm)
        _save(_alarms)

    return (
        f"Alarm set for {h:02d}:{mn:02d} {day_label}, sir. "
        f"Label: '{alarm_label}'."
    )


def list_alarms() -> str:
    if not _alarms:
        return "No alarms set, sir. Say 'set alarm for 7am daily' to create one."
    lines = [f"You have {len(_alarms)} alarm(s):"]
    for i, a in enumerate(_alarms, 1):
        days_str = ", ".join(_DAY_NAMES[d] for d in a["days"])
        status   = "ON" if a["enabled"] else "OFF"
        lines.append(f"{i}. {a['hour']:02d}:{a['minute']:02d} — {a['label']} [{days_str}] [{status}]")
    return "\n".join(lines)


def cancel_alarm(keyword: str) -> str:
    keyword = keyword.lower().strip()
    with _lock:
        if keyword.isdigit():
            idx = int(keyword) - 1
            if 0 <= idx < len(_alarms):
                removed = _alarms.pop(idx)
                _save(_alarms)
                return f"Alarm '{removed['label']}' cancelled, sir."
        for i, a in enumerate(_alarms):
            if keyword in a["label"].lower():
                removed = _alarms.pop(i)
                _save(_alarms)
                return f"Alarm '{removed['label']}' cancelled, sir."
    return f"No alarm matching '{keyword}' found, sir."


# ── Background checker ────────────────────────────────────────────────────────

def _alarm_loop() -> None:
    while True:
        now     = datetime.now()
        weekday = now.weekday()
        today   = now.strftime("%Y-%m-%d")

        with _lock:
            for alarm in _alarms:
                if not alarm["enabled"]:
                    continue
                if weekday not in alarm["days"]:
                    continue
                if alarm["hour"] == now.hour and alarm["minute"] == now.minute:
                    fire_key = f"{today}_{alarm['hour']:02d}:{alarm['minute']:02d}"
                    if alarm.get("last_fired") != fire_key:
                        alarm["last_fired"] = fire_key
                        _save(_alarms)
                        if _speak_fn:
                            msg = f"Alarm, sir. {alarm['label']}."
                            threading.Thread(target=_speak_fn, args=(msg,), daemon=True).start()

        time.sleep(30)


def start_alarm_checker() -> None:
    global _started
    if _started:
        return
    _started = True
    threading.Thread(target=_alarm_loop, daemon=True, name="AlarmClock").start()
