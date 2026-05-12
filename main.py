"""
J.A.R.V.I.S. — Terminal Entry Point  v3.0  (GPU Elite Edition)
Just A Rather Very Intelligent System  |  Windows Edition

Voice: always-listening by default (no wake word needed!)
       Say "sleep" or "standby" to switch to wake-word mode.
Text:  type directly in terminal at any time, press Enter
Exit:  type "exit" or "quit"

For the Iron Man HUD GUI run:  python main_gui.py
"""

import os
import sys
import threading

from colorama import Fore, Style, init
init(autoreset=True)

from config import OPENAI_API_KEY, GROQ_API_KEY, MEMORY_FILE, WAKE_WORD, ALWAYS_LISTENING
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


def _ollama_running() -> bool:
    try:
        import urllib.request
        urllib.request.urlopen("http://localhost:11434/api/tags", timeout=1)
        return True
    except Exception:
        return False


# ── Banner ────────────────────────────────────────────────────────────────────

BANNER = f"""\
{Fore.CYAN}
  ╔══════════════════════════════════════════════════════════════════════╗
  ║   J . A . R . V . I . S .  —  GPU Elite Edition  v3.0          ║
  ║   Ollama Local LLM  ·  Whisper GPU  ·  Kokoro TTS  ·  Proactive  ║
  ║   Always-Listening  |  run  python main_gui.py  for HUD          ║
  ╚══════════════════════════════════════════════════════════════════════╝
{Style.RESET_ALL}"""


# ── Application ───────────────────────────────────────────────────────────────

class JarvisApp:

    def __init__(self):
        print(f"{Fore.YELLOW}  [BOOT] Initialising memory core …{Style.RESET_ALL}")
        self.memory = Memory(filepath=MEMORY_FILE)

        print(f"{Fore.YELLOW}  [BOOT] Loading AI brain (Ollama / Groq / OpenAI) …{Style.RESET_ALL}")
        self.brain  = Brain(memory=self.memory)

        print(f"{Fore.YELLOW}  [BOOT] Spinning up full-duplex voice pipeline …{Style.RESET_ALL}")
        self.pipeline = VoicePipeline(on_command=self._handle_command)

        print(f"{Fore.YELLOW}  [BOOT] Starting proactive background monitor …{Style.RESET_ALL}")
        self._monitor = ProactiveMonitor(speak_fn=self.pipeline.tts.speak)
        self._monitor.start()
        reminder_module.set_speak_fn(self.pipeline.tts.speak)
        focus_module.set_speak_fn(self.pipeline.tts.speak)
        pomodoro_module.set_speak_fn(self.pipeline.tts.speak)
        briefing_module.set_speak_fn(self.pipeline.tts.speak)
        alarm_module.set_speak_fn(self.pipeline.tts.speak)
        alarm_module.start_alarm_checker()
        start_clipboard_monitoring()
        behaviour_module.set_speak_fn(self.pipeline.tts.speak)
        behaviour_module.start_behaviour_engine()
        transcription_module.set_speak_fn(self.pipeline.tts.speak)
        _auto_time = os.getenv("DAILY_BRIEFING_TIME", "").strip()
        if _auto_time:
            briefing_module.schedule_briefing(_auto_time)
            print(f"  [BOOT] Daily briefing scheduled for {_auto_time}")

    # ── Command handler ───────────────────────────────────────────────────────

    def _handle_command(self, text: str):
        """Voice or text command → stream through brain → speak + print."""
        print(f"\n{Fore.WHITE}  You   : {text}{Style.RESET_ALL}")
        print(f"{Fore.CYAN}  JARVIS: {Style.RESET_ALL}", end="", flush=True)

        reply_parts = []

        def token_iter():
            for token in self.brain.process_streaming(text):
                print(token, end="", flush=True)
                reply_parts.append(token)
                yield token
            print()  # newline after response

        self.pipeline.speak_streaming(token_iter())

    # ── Text input loop ───────────────────────────────────────────────────────

    def _text_loop(self):
        print(f"{Fore.GREEN}  [TEXT] Terminal active — type a command or 'exit'.{Style.RESET_ALL}\n")
        while True:
            try:
                text = input(f"{Fore.WHITE}  You   : {Style.RESET_ALL}").strip()
            except (EOFError, KeyboardInterrupt):
                self._farewell()
                return
            if not text:
                continue
            if text.lower() in {"exit", "quit", "shutdown jarvis", ":q"}:
                self._farewell()
                return
            threading.Thread(
                target=self.pipeline.process_text,
                args=(text,),
                daemon=True,
                name="TextPipeline",
            ).start()

    def _farewell(self):
        msg = "All systems shutting down. Goodbye, sir. It has been a pleasure."
        print(f"\n{Fore.CYAN}  JARVIS: {msg}{Style.RESET_ALL}\n")
        self.pipeline.speak(msg)
        self.pipeline.stop()
        os._exit(0)

    # ── Start ─────────────────────────────────────────────────────────────────

    def start(self):
        print(BANNER)
        self.pipeline.start()

        greeting = self.brain.get_greeting()
        print(f"{Fore.CYAN}  JARVIS: {greeting}{Style.RESET_ALL}\n")
        threading.Thread(
            target=self.pipeline.speak, args=(greeting,), daemon=True
        ).start()

        print(f"{Fore.GREEN}  [WAKE] Say '{WAKE_WORD}' to activate voice mode.{Style.RESET_ALL}")
        self._text_loop()


# ── Entry Point ───────────────────────────────────────────────────────────────

if __name__ == "__main__":
    if not OPENAI_API_KEY and not GROQ_API_KEY and not _ollama_running():
        print(
            f"{Fore.RED}\n  [ERROR] No AI engine found.\n"
            f"          Open .env and add either:\n"
            f"            GROQ_API_KEY=gsk_...   (free at console.groq.com)\n"
            f"            OPENAI_API_KEY=sk-...  (paid)\n"
            f"          Or start Ollama:  ollama serve\n{Style.RESET_ALL}"
        )
        sys.exit(1)

    app = JarvisApp()
    app.start()
