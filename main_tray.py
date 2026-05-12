"""
J.A.R.V.I.S. — System Tray Entry Point  v1.0

Run this to start JARVIS as a system tray application.
JARVIS loads silently — no window until you click the tray icon.

    python main_tray.py

Controls:
  • Left-click tray icon  → toggle HUD
  • Right-click           → Show HUD / Mute / Status / Exit

The full Iron Man HUD (main_gui.py) runs behind the scenes.
This wrapper adds the tray icon on top.
"""

import sys
import threading

from PyQt6.QtWidgets import QApplication

from config import OPENAI_API_KEY, GROQ_API_KEY, MEMORY_FILE
from jarvis.brain import Brain
from jarvis.memory import Memory
from jarvis.voice.pipeline import VoicePipeline
from jarvis.agents.proactive import ProactiveMonitor
from jarvis.plugins import reminders as reminder_module
from jarvis.plugins import focus_mode as focus_module
import jarvis.plugins.pomodoro as pomodoro_module
import jarvis.plugins.daily_briefing as briefing_module
import jarvis.plugins.alarm_clock as alarm_module
import jarvis.plugins.behaviour as behaviour_module
import jarvis.plugins.transcription as transcription_module
from jarvis.plugins.clipboard_history import start_monitoring as start_clipboard_monitoring
from jarvis.tray import JarvisTray
from gui.hud import JarvisHUD, State


def _ollama_running() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=1)
        return True
    except Exception:
        return False


def main():
    if not OPENAI_API_KEY and not GROQ_API_KEY and not _ollama_running():
        print(
            "\n  [ERROR] No AI engine found.\n"
            "          Open .env and add GROQ_API_KEY=gsk_... (free)\n"
            "          Or start Ollama:  ollama serve\n"
        )
        sys.exit(1)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    # ── Core systems ──────────────────────────────────────────────────────────
    memory   = Memory(filepath=MEMORY_FILE)
    brain    = Brain(memory=memory)
    hud      = JarvisHUD()

    # ── Command handler ───────────────────────────────────────────────────────
    def handle_command(text: str):
        hud.signals.user_spoke.emit(text)
        hud.signals.state_changed.emit(State.THINK)

        def _run():
            hud.signals.state_changed.emit(State.SPEAK)
            for token in brain.process_streaming(text):
                hud.signals.jarvis_token.emit(token)
            hud.signals.jarvis_done.emit()
            hud.signals.state_changed.emit(State.SLEEP)
            # Record command for self-learning
            behaviour_module.record_command("voice_command", text)

        threading.Thread(target=_run, daemon=True, name="BrainThread").start()

    # ── Voice pipeline ────────────────────────────────────────────────────────
    pipeline = VoicePipeline(on_command=handle_command)

    # ── Proactive + plugin hooks ──────────────────────────────────────────────
    monitor = ProactiveMonitor(speak_fn=pipeline.tts.speak)
    monitor.start()
    reminder_module.set_speak_fn(pipeline.tts.speak)
    focus_module.set_speak_fn(pipeline.tts.speak)
    pomodoro_module.set_speak_fn(pipeline.tts.speak)
    briefing_module.set_speak_fn(pipeline.tts.speak)
    alarm_module.set_speak_fn(pipeline.tts.speak)
    alarm_module.start_alarm_checker()
    start_clipboard_monitoring()
    behaviour_module.set_speak_fn(pipeline.tts.speak)
    behaviour_module.start_behaviour_engine()
    transcription_module.set_speak_fn(pipeline.tts.speak)

    import os as _os
    _auto_time = _os.getenv("DAILY_BRIEFING_TIME", "").strip()
    if _auto_time:
        briefing_module.schedule_briefing(_auto_time)

    # Patch HUD LISTEN state on wake word
    _orig_wake = pipeline.wake.on_wake

    def _patched_wake():
        hud.signals.state_changed.emit(State.LISTEN)
        _orig_wake()

    pipeline.wake.on_wake = _patched_wake

    # ── Text input → pipeline ─────────────────────────────────────────────────
    def on_text(text: str):
        threading.Thread(
            target=pipeline.process_text,
            args=(text,),
            daemon=True,
            name="TextThread",
        ).start()

    hud.on_text_submitted = on_text

    # ── Tray icon ─────────────────────────────────────────────────────────────
    tray = JarvisTray(
        on_show_hud  = hud.show,
        on_hide_hud  = hud.hide,
        on_mute      = pipeline.tts.toggle_mute,
        on_exit      = lambda: (_os.kill(_os.getpid(), 9)),
        get_status   = lambda: f"J.A.R.V.I.S. \u2014 {'Muted' if pipeline.tts.is_muted else 'Listening' if pipeline._active else 'Standby'}",
    )
    tray.start(show_hud_on_start=False)   # Start hidden — tray click to show

    # ── Wire tray notifications to proactive alerts ───────────────────────────
    _orig_speak = pipeline.tts.speak

    def _speak_with_tray(text: str):
        _orig_speak(text)
        # Surface critical alerts as tray notifications too
        lower = text.lower()
        if any(w in lower for w in ("warning", "storm", "critical", "urgent", "alert", "danger")):
            tray.notify(text[:120], "J.A.R.V.I.S. Alert")

    monitor._speak = _speak_with_tray

    # ── Launch ────────────────────────────────────────────────────────────────
    pipeline.start()

    print("  [TRAY] J.A.R.V.I.S. running in system tray — right-click the tray icon near the clock.")
    print("  [TRAY] Left-click to show HUD. Right-click for options.")

    # Speak greeting silently (no window needed)
    def _greet():
        greeting = brain.get_greeting()
        pipeline.speak(greeting)

    threading.Thread(target=_greet, daemon=True, name="GreetThread").start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
