"""
J.A.R.V.I.S. — Pomodoro Timer
Classic work/break productivity cycle timer with voice alerts.
No external packages needed — uses Python stdlib threading only.

Default: 25 min work + 5 min break × 4 cycles
"""

import threading
import time
from datetime import datetime
from typing import Callable, Optional


# Module-level state
_speak_fn: Optional[Callable]          = None
_timer_thread: Optional[threading.Thread] = None
_stop_event = threading.Event()
_status: dict = {
    "active":    False,
    "phase":     "idle",
    "cycle":     0,
    "total":     0,
    "end_time":  None,
    "work_min":  25,
    "break_min": 5,
}


def set_speak_fn(fn: Callable) -> None:
    global _speak_fn
    _speak_fn = fn


def _speak(text: str) -> None:
    """Fire-and-forget speak call so timer loop doesn't block."""
    if _speak_fn:
        threading.Thread(target=_speak_fn, args=(text,), daemon=True).start()


def _pomodoro_loop(work_min: int, break_min: int, total_cycles: int) -> None:
    global _status

    for cycle in range(1, total_cycles + 1):
        if _stop_event.is_set():
            break

        # ── Work phase ────────────────────────────────────────────────────────
        _status.update({
            "active":   True,
            "phase":    "work",
            "cycle":    cycle,
            "total":    total_cycles,
            "end_time": time.time() + work_min * 60,
        })

        if cycle == 1:
            _speak(
                f"Pomodoro session started. {total_cycles} cycles of "
                f"{work_min} minutes work and {break_min} minutes break. "
                f"Cycle one — let's focus, sir."
            )
        else:
            _speak(f"Cycle {cycle} of {total_cycles} starting. Focus time — {work_min} minutes, sir.")

        _stop_event.wait(work_min * 60)

        if _stop_event.is_set():
            break

        # ── Break phase ───────────────────────────────────────────────────────
        if cycle < total_cycles:
            _status.update({
                "phase":    "break",
                "end_time": time.time() + break_min * 60,
            })
            _speak(
                f"Work session {cycle} complete, sir. "
                f"Take a {break_min}-minute break — stand up, stretch, hydrate."
            )
            _stop_event.wait(break_min * 60)

            if _stop_event.is_set():
                break
        else:
            # Final cycle done
            _speak(
                f"All {total_cycles} Pomodoro cycles complete, sir. "
                "Outstanding focus session. Take a full 15 to 20 minute break — you've earned it."
            )

    _status["active"] = False
    _status["phase"]  = "done"


def start_pomodoro(
    work_min: int = 25,
    break_min: int = 5,
    cycles: int = 4,
) -> str:
    global _timer_thread, _stop_event, _status

    if _status.get("active"):
        return (
            f"A Pomodoro session is already running — "
            f"cycle {_status['cycle']} of {_status['total']}, "
            f"currently in {_status['phase']} phase, sir."
        )

    work_min  = max(1, min(120, work_min))
    break_min = max(1, min(60,  break_min))
    cycles    = max(1, min(20,  cycles))

    _stop_event = threading.Event()
    _status = {
        "active":    True,
        "phase":     "starting",
        "cycle":     1,
        "total":     cycles,
        "end_time":  None,
        "work_min":  work_min,
        "break_min": break_min,
    }

    _timer_thread = threading.Thread(
        target=_pomodoro_loop,
        args=(work_min, break_min, cycles),
        daemon=True,
        name="PomodoroTimer",
    )
    _timer_thread.start()

    total_focus = cycles * work_min
    return (
        f"Pomodoro session started: {cycles} cycles of "
        f"{work_min} min work + {break_min} min break. "
        f"Total focus time: {total_focus} minutes, sir."
    )


def stop_pomodoro() -> str:
    global _status
    if not _status.get("active"):
        return "No active Pomodoro session to stop, sir."
    _stop_event.set()
    _status["active"] = False
    _status["phase"]  = "stopped"
    return "Pomodoro session stopped, sir."


def pomodoro_status() -> str:
    phase = _status.get("phase", "idle")

    if not _status.get("active"):
        if phase == "done":
            return (
                f"Last Pomodoro session completed all {_status.get('total', '?')} cycles, sir."
            )
        if phase == "stopped":
            return "The Pomodoro timer was stopped manually, sir."
        return "No active Pomodoro session, sir. Say 'start pomodoro' to begin."

    cycle     = _status.get("cycle", 0)
    total     = _status.get("total", 0)
    end_time  = _status.get("end_time")
    remaining = ""

    if end_time:
        secs = max(0, int(end_time - time.time()))
        mins, s = divmod(secs, 60)
        remaining = f" — {mins}m {s:02d}s remaining in this {phase} phase"

    return f"Pomodoro: cycle {cycle} of {total}, {phase} phase{remaining}, sir."
