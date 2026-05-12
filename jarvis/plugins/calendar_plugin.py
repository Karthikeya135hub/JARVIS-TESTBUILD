"""
J.A.R.V.I.S. — Calendar Plugin
Reads events from any ICS calendar URL — works with Google Calendar, Outlook, Apple Calendar.
No OAuth2 needed — uses the calendar's secret ICS link.

Setup (Google Calendar):
  1. Open Google Calendar → Settings (gear icon)
  2. Click on your calendar name under "My Calendars"
  3. Scroll to "Integrate calendar"
  4. Copy the "Secret address in iCal format" URL
  5. Paste it in .env as:  CALENDAR_ICS_URL=https://calendar.google.com/calendar/ical/...

.env key: CALENDAR_ICS_URL

Requires: pip install icalendar
"""

import os
from datetime import date, datetime, timezone, timedelta


def _get_url() -> str:
    return os.getenv("CALENDAR_ICS_URL", "").strip()


def _fetch_calendar():
    """Download and parse the ICS calendar. Returns (Calendar, error_str)."""
    url = _get_url()
    if not url:
        return None, (
            "Calendar not configured, sir. "
            "Set CALENDAR_ICS_URL in your .env file. "
            "For Google Calendar: Settings → [Calendar] → Integrate calendar → "
            "'Secret address in iCal format'."
        )

    try:
        import urllib.request
        req = urllib.request.Request(url, headers={"User-Agent": "Jarvis/3.0"})
        with urllib.request.urlopen(req, timeout=10) as r:
            raw = r.read()
    except Exception as e:
        return None, f"Could not fetch calendar: {e}"

    try:
        from icalendar import Calendar
        cal = Calendar.from_ical(raw)
        return cal, None
    except ImportError:
        return None, "icalendar package not installed. Run: pip install icalendar"
    except Exception as e:
        return None, f"Could not parse calendar: {e}"


def _to_datetime(dt_val) -> datetime:
    """Convert icalendar date or datetime to a timezone-aware datetime."""
    if isinstance(dt_val, datetime):
        if dt_val.tzinfo is None:
            return dt_val.replace(tzinfo=timezone.utc)
        return dt_val.astimezone(timezone.utc)
    if isinstance(dt_val, date):
        return datetime(dt_val.year, dt_val.month, dt_val.day, tzinfo=timezone.utc)
    return None


def _is_all_day(dt_val) -> bool:
    """Check if the event is an all-day event (plain date, not datetime)."""
    from icalendar import vDatetime, vDate
    return isinstance(dt_val, date) and not isinstance(dt_val, datetime)


def _event_time_str(dtstart_val) -> str:
    raw = dtstart_val.dt if hasattr(dtstart_val, "dt") else dtstart_val
    if _is_all_day(raw):
        return "All day"
    dt = _to_datetime(raw)
    if dt:
        # Convert to local time
        local = dt.astimezone()
        return local.strftime("%I:%M %p")
    return ""


class CalendarPlugin:

    @staticmethod
    def get_today_events() -> str:
        cal, err = _fetch_calendar()
        if err:
            return err

        today  = date.today()
        events = []

        for component in cal.walk():
            if component.name != "VEVENT":
                continue
            dtstart = component.get("DTSTART")
            if not dtstart:
                continue
            raw = dtstart.dt if hasattr(dtstart, "dt") else dtstart
            dt  = _to_datetime(raw)
            if dt and dt.date() == today:
                summary  = str(component.get("SUMMARY", "Untitled event"))
                time_str = _event_time_str(dtstart)
                location = str(component.get("LOCATION", ""))
                loc_str  = f" @ {location}" if location else ""
                events.append((time_str, f"{time_str}: {summary}{loc_str}"))

        if not events:
            return f"No events scheduled for today ({today.strftime('%A, %B %d')}), sir."

        events.sort()
        header = f"You have {len(events)} event(s) today ({today.strftime('%A, %B %d')}):\n"
        return header + "\n".join(e[1] for e in events)

    @staticmethod
    def get_week_events() -> str:
        cal, err = _fetch_calendar()
        if err:
            return err

        today    = date.today()
        week_end = today + timedelta(days=7)
        events   = []

        for component in cal.walk():
            if component.name != "VEVENT":
                continue
            dtstart = component.get("DTSTART")
            if not dtstart:
                continue
            raw = dtstart.dt if hasattr(dtstart, "dt") else dtstart
            dt  = _to_datetime(raw)
            if dt and today <= dt.date() <= week_end:
                summary  = str(component.get("SUMMARY", "Untitled event"))
                day_str  = dt.astimezone().strftime("%A %b %d")
                time_str = _event_time_str(dtstart)
                events.append((dt, f"{day_str} {time_str}: {summary}"))

        if not events:
            return "No events scheduled in the next 7 days, sir."

        events.sort(key=lambda x: x[0])
        header = f"You have {len(events)} event(s) in the next 7 days:\n"
        return header + "\n".join(e[1] for e in events)

    @staticmethod
    def get_upcoming(days: int = 3) -> str:
        cal, err = _fetch_calendar()
        if err:
            return err

        today    = date.today()
        end_date = today + timedelta(days=days)
        events   = []

        for component in cal.walk():
            if component.name != "VEVENT":
                continue
            dtstart = component.get("DTSTART")
            if not dtstart:
                continue
            raw = dtstart.dt if hasattr(dtstart, "dt") else dtstart
            dt  = _to_datetime(raw)
            if dt and today <= dt.date() <= end_date:
                summary  = str(component.get("SUMMARY", "Untitled event"))
                day_str  = dt.astimezone().strftime("%A")
                time_str = _event_time_str(dtstart)
                events.append((dt, f"{day_str} {time_str}: {summary}"))

        if not events:
            return f"Nothing scheduled for the next {days} days, sir."

        events.sort(key=lambda x: x[0])
        return "\n".join(e[1] for e in events)
