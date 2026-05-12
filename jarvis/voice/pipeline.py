"""
J.A.R.V.I.S. — Full Duplex Voice Pipeline
The crown jewel. Makes Jarvis feel like a living system:
  • Always-on wake word in the background
  • Interrupts mid-sentence when user starts speaking  
  • VAD-based interrupt monitor (no button needed)
  • Streaming TTS for ultra-low latency
  • Clean thread architecture — no deadlocks
"""

import threading
import time
from typing import Callable, Iterator, Optional

import pyaudio
import webrtcvad

from config import SAMPLE_RATE, WAKE_WORD, ALWAYS_LISTENING
from jarvis.voice.wake_word import WakeWordEngine
from jarvis.voice.stt import STTEngine
from jarvis.voice.tts import TTSEngine


class VoicePipeline:
    # Interrupt detection config
    INTERRUPT_FRAME_SIZE = int(SAMPLE_RATE * 30 / 1000)   # 30ms frames
    INTERRUPT_THRESH     = 3                                # consecutive speech frames to trigger

    def __init__(self, on_command: Callable[[str], None]):
        self.on_command       = on_command
        self.tts              = TTSEngine()
        self.stt              = STTEngine()

        self._command_lock    = threading.Lock()
        self._processing      = threading.Event()
        self._stop_listen     = threading.Event()
        self._interrupt_active = threading.Event()
        self._active          = False
        self._always_on       = ALWAYS_LISTENING  # no wake word needed when True

        self.wake = WakeWordEngine(on_wake=self._on_wake_callback)

    # ── Wake Word Callback ────────────────────────────────────────────────────

    def _on_wake_callback(self):
        """
        Called from the wake word thread when "Jarvis" is detected.
        If Jarvis is mid-speech → interrupt immediately, then listen.
        """
        if self.tts.is_speaking:
            print("\033[33m  [Full-Duplex] Interrupted mid-speech.\033[0m")
            self.tts.stop()
            time.sleep(0.1)  # brief gap so mic doesn't pick up TTS tail

        # Prevent overlapping command cycles
        if not self._command_lock.acquire(blocking=False):
            return
        try:
            self._active = True
            if not self.tts.is_speaking:
                self.tts.speak("Yes, sir?")
            self._listen_cycle()
        finally:
            self._command_lock.release()

    # ── Listen → Process ─────────────────────────────────────────────────────

    def _listen_cycle(self):
        """Record → transcribe → dispatch command. One full turn."""
                self._stop_listen.clear()
                try:
                    text = self.stt.listen_and_transcribe(stop_event=self._stop_listen)
                except OSError:
                    time.sleep(2.0)
                    continue
        if not text or not text.strip():
            self._active = False
            return

        # Sleep / standby commands
        lc = text.lower().strip()
        if any(w in lc for w in ("sleep", "standby", "goodbye", "go to sleep", "good night")):
            self._active = False
            self.tts.speak(
                f"Understood, sir. Entering standby mode. "
                f"Just say '{WAKE_WORD}' whenever you need me."
            )
            return

        self._processing.set()
        try:
            self.on_command(text)
        finally:
            self._processing.clear()

    # ── Interrupt Monitor (Full Duplex) ───────────────────────────────────────

    def _interrupt_monitor(self):
        """
        Dedicated background thread.
        Monitors the microphone ONLY while Jarvis is speaking.
        If user speech is detected → stop TTS → start listen cycle.
        This is what makes it feel human — no push-to-talk needed.
        """
        vad          = webrtcvad.Vad(3)   # Max aggressiveness
        pa           = pyaudio.PyAudio()
        stream       = pa.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=self.INTERRUPT_FRAME_SIZE,
        )
        speech_count = 0

        try:
            while self._interrupt_active.is_set():
                frame = stream.read(self.INTERRUPT_FRAME_SIZE, exception_on_overflow=False)

                # Only watch for interrupts while Jarvis is speaking
                if not self.tts.is_speaking:
                    speech_count = 0
                    time.sleep(0.01)
                    continue

                try:
                    if vad.is_speech(frame, SAMPLE_RATE):
                        speech_count += 1
                        if speech_count >= self.INTERRUPT_THRESH:
                            speech_count = 0
                            print("\033[33m  [Full-Duplex] User speaking — interrupting.\033[0m")
                            self.tts.stop()
                            time.sleep(0.15)  # drain mic buffer after TTS stops
                            if self._command_lock.acquire(blocking=True, timeout=1.0):
                                try:
                                    self._active = True
                                    self._listen_cycle()
                                finally:
                                    self._command_lock.release()
                    else:
                        speech_count = max(0, speech_count - 1)
                except Exception:
                    speech_count = 0
        finally:
            stream.close()
            pa.terminate()

    # ── Public API ────────────────────────────────────────────────────────────

    def speak(self, text: str):
        """Speak a string directly."""
        self.tts.speak(text)

    def speak_streaming(self, token_iter: Iterator[str]):
        """Pass a streaming token iterator to TTS for immediate chunked playback."""
        self.tts.speak_streaming(token_iter)

    def process_text(self, text: str):
        """
        Handle a command typed in the terminal.
        Runs on a background thread so it doesn't block the input loop.
        """
        if self._command_lock.acquire(blocking=True, timeout=5.0):
            try:
                self._active = True
                self._processing.set()
                try:
                    self.on_command(text)
                finally:
                    self._processing.clear()
            finally:
                self._command_lock.release()

    def start(self):
        """Start wake word engine + interrupt monitor + optional always-listening loop."""
        self._interrupt_active.set()
        threading.Thread(
            target=self._interrupt_monitor,
            daemon=True,
            name="InterruptMonitor",
        ).start()

        if self._always_on:
            print("  [Pipeline] Always-listening mode ACTIVE — no wake word needed.")
            threading.Thread(
                target=self._always_listen_loop,
                daemon=True,
                name="AlwaysListen",
            ).start()
        else:
            self.wake.start()

    def stop(self):
        """Clean shutdown."""
        self._interrupt_active.clear()
        self._stop_listen.set()
        if not self._always_on:
            self.wake.stop()
        self.tts.stop()

    # ── Always-Listening Loop ────────────────────────────────────────────────────

    def _always_listen_loop(self):
        """
        Continuously listen without a wake word.
        Behaves like Jarvis in the movies — always there, always ready.
        Short utterances (<2 chars) are silently discarded as background noise.
        """
        while self._interrupt_active.is_set():
            # Don't record while Jarvis is speaking
            if self.tts.is_speaking or self._processing.is_set():
                time.sleep(0.1)
                continue

            if not self._command_lock.acquire(blocking=True, timeout=2.0):
                continue
            try:
                self._stop_listen.clear()
                text = self.stt.listen_and_transcribe(stop_event=self._stop_listen)
                if not text or len(text.strip()) < 3:
                    continue
                lc = text.lower().strip()
                if any(w in lc for w in ("sleep", "standby", "go to sleep", "good night")):
                    self.tts.speak(
                        f"Entering standby, sir. Say '{WAKE_WORD}' to wake me or "
                        f"toggle always-listening in your settings."
                    )
                    # Switch back to wake-word mode
                    self._always_on = False
                    self.wake.start()
                    return
                self._active = True
                self._processing.set()
                try:
                    self.on_command(text)
                finally:
                    self._processing.clear()
                    self._active = False
            finally:
                self._command_lock.release()
