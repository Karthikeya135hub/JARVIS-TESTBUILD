"""
J.A.R.V.I.S. — HUD Entry Point
Run this for the full Iron Man-style visual interface.

    python main_gui.py

Terminal mode (no GUI):
    python main.py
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
from jarvis.plugins.clipboard_history import start_monitoring as start_clipboard_monitoring
import jarvis.plugins.behaviour as behaviour_module
import jarvis.plugins.transcription as transcription_module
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
            "          Open .env and add either:\n"
            "            GROQ_API_KEY=gsk_...   (free)\n"
            "            OPENAI_API_KEY=sk-...  (paid)\n"
            "          Or start Ollama:  ollama serve\n"
        )
        sys.exit(1)

    app = QApplication(sys.argv)
    app.setStyle("Fusion")

    memory = Memory(filepath=MEMORY_FILE)
    brain  = Brain(memory=memory)
    hud    = JarvisHUD()

    def handle_command(text: str):
        hud.signals.user_spoke.emit(text)
        hud.signals.state_changed.emit(State.THINK)

        def _run():
            hud.signals.state_changed.emit(State.SPEAK)
            for token in brain.process_streaming(text):
                hud.signals.jarvis_token.emit(token)
            hud.signals.jarvis_done.emit()
            hud.signals.state_changed.emit(State.SLEEP)

        threading.Thread(target=_run, daemon=True, name="BrainThread").start()

    hud.show()

    def _init_and_start():
        pipeline = VoicePipeline(on_command=handle_command)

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

        _orig_wake = pipeline.wake.on_wake

        def _patched_wake():
            hud.signals.state_changed.emit(State.LISTEN)
            _orig_wake()

        pipeline.wake.on_wake = _patched_wake

        def on_text(text: str):
            threading.Thread(
                target=pipeline.process_text,
                args=(text,),
                daemon=True,
                name="TextThread",
            ).start()

        hud.on_text_submitted = on_text

        pipeline.start()

        greeting = brain.get_greeting()
        hud.signals.state_changed.emit(State.SPEAK)
        hud.signals.jarvis_token.emit(greeting)
        hud.signals.jarvis_done.emit()
        pipeline.speak(greeting)
        hud.signals.state_changed.emit(State.SLEEP)

    threading.Thread(target=_init_and_start, daemon=True, name="InitThread").start()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()

