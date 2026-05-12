"""
J.A.R.V.I.S. — Wake Word Engine
Priority order:
  1. Picovoice Porcupine  — offline, <1 ms, best accuracy (free key required)
  2. Vosk keyword spotting — offline, ~200 ms, no key needed
  3. Google STT fallback  — online, works everywhere
"""

import struct
import threading
from typing import Callable, Optional

from config import PORCUPINE_ACCESS_KEY, VOSK_MODEL_PATH, WAKE_WORD, SAMPLE_RATE


class WakeWordEngine:
    def __init__(self, on_wake: Callable[[], None]):
        self.on_wake   = on_wake
        self._running  = False
        self._thread: Optional[threading.Thread] = None
        self._engine   = self._detect_engine()
        print(f"  [WakeWord] Engine → {self._engine.upper()}")

    # ── Engine Selection ──────────────────────────────────────────────────────

    def _detect_engine(self) -> str:
        if PORCUPINE_ACCESS_KEY:
            try:
                import pvporcupine  # noqa
                return "porcupine"
            except ImportError:
                print("  [WakeWord] pvporcupine not installed → falling back to vosk")

        try:
            import os
            from vosk import Model  # noqa
            if os.path.exists(VOSK_MODEL_PATH):
                return "vosk"
        except ImportError:
            pass

        print("  [WakeWord] Vosk model not found → using Google STT (online)")
        return "google"

    # ── Porcupine (best) ──────────────────────────────────────────────────────

    def _run_porcupine(self):
        import pvporcupine
        import pyaudio

        porcupine = pvporcupine.create(
            access_key=PORCUPINE_ACCESS_KEY,
            keywords=["jarvis"],
        )
        pa = pyaudio.PyAudio()
        stream = pa.open(
            rate=porcupine.sample_rate,
            channels=1,
            format=pyaudio.paInt16,
            input=True,
            frames_per_buffer=porcupine.frame_length,
        )
        try:
            while self._running:
                pcm = stream.read(porcupine.frame_length, exception_on_overflow=False)
                pcm = struct.unpack_from("h" * porcupine.frame_length, pcm)
                if porcupine.process(pcm) >= 0:
                    self.on_wake()
        finally:
            stream.close()
            pa.terminate()
            porcupine.delete()

    # ── Vosk Keyword Spotting ─────────────────────────────────────────────────

    def _run_vosk(self):
        import json
        import pyaudio
        from vosk import Model, KaldiRecognizer

        model  = Model(VOSK_MODEL_PATH)
        rec    = KaldiRecognizer(model, SAMPLE_RATE)
        pa     = pyaudio.PyAudio()
        stream = pa.open(
            format=pyaudio.paInt16,
            channels=1,
            rate=SAMPLE_RATE,
            input=True,
            frames_per_buffer=4000,
        )
        try:
            while self._running:
                data = stream.read(4000, exception_on_overflow=False)
                if rec.AcceptWaveform(data):
                    result = json.loads(rec.Result())
                    if WAKE_WORD in result.get("text", "").lower():
                        self.on_wake()
        finally:
            stream.close()
            pa.terminate()

    # ── Google STT Fallback ───────────────────────────────────────────────────

    def _run_google(self):
        import speech_recognition as sr
        rec = sr.Recognizer()
        rec.energy_threshold        = 300
        rec.dynamic_energy_threshold = True
        with sr.Microphone(sample_rate=SAMPLE_RATE) as source:
            rec.adjust_for_ambient_noise(source, duration=1)

        while self._running:
            try:
                with sr.Microphone(sample_rate=SAMPLE_RATE) as source:
                    audio = rec.listen(source, timeout=3, phrase_time_limit=3)
                text = rec.recognize_google(audio).lower()
                if WAKE_WORD in text:
                    self.on_wake()
            except Exception:
                pass

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def start(self):
        self._running = True
        target = {
            "porcupine": self._run_porcupine,
            "vosk":      self._run_vosk,
            "google":    self._run_google,
        }[self._engine]
        self._thread = threading.Thread(target=target, daemon=True, name="WakeWordThread")
        self._thread.start()

    def stop(self):
        self._running = False
