"""
J.A.R.V.I.S. — Wake Word Engine  v2.0

Tier 1 (Neural)  : openwakeword — fully offline, near-zero latency, no API key
Tier 2 (Fallback): Google STT keyword match — reliable, works without openwakeword

Behaviour:
  • Always runs in a daemon thread
  • Calls on_wake() when the wake word is detected
  • set_active(True) suppresses detection while Jarvis is already engaged
  • Cooldown prevents double-triggers
"""

import threading
import time
from typing import Callable, Optional

import pyaudio
import speech_recognition as sr

RATE     = 16_000
CHANNELS = 1

# ── openwakeword (optional) ───────────────────────────────────────────────────
try:
    import numpy as np
    from openwakeword.model import Model as _OWWModel  # type: ignore
    _OWW_OK = True
except ImportError:
    _OWW_OK = False


class WakeWordEngine:
    """
    Always-on wake word detector.

    Neural path  : openwakeword with any available pre-trained model.
                   If "hey_jarvis" isn't available, falls back to the first
                   model in the library (e.g. "alexa" for testing).
    Fallback path: Short-burst Google STT, checking for the wake word string.
    """

    def __init__(self, wake_word: str = "jarvis", threshold: float = 0.5):
        self.wake_word = wake_word.lower()
        self.threshold = threshold

        self._running     = False
        self._active      = False    # True = Jarvis already engaged, suppress
        self._neural      = False
        self._model: Optional[object] = None
        self._pa          = pyaudio.PyAudio()

        if _OWW_OK:
            self._model, self._neural = self._load_oww()

    # ── openwakeword loader ───────────────────────────────────────────────────

    @staticmethod
    def _load_oww():
        """
        Try to load the best available openwakeword model.
        Priority: hey_jarvis → hey_mycroft → any available model.
        Returns (model, True) on success, (None, False) on failure.
        """
        candidates = ["hey_jarvis", "hey_mycroft", "alexa", "hey_rhasspy"]
        for name in candidates:
            try:
                m = _OWWModel(wakeword_models=[name], inference_framework="onnx")
                return m, True
            except Exception:
                continue
        # Try default (no args — loads whatever is installed)
        try:
            m = _OWWModel(inference_framework="onnx")
            return m, True
        except Exception:
            return None, False

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def using_neural(self) -> bool:
        return self._neural

    def set_active(self, active: bool):
        """Suppress wake word detection while Jarvis is already listening/speaking."""
        self._active = active

    def start(self, on_wake: Callable):
        """Start wake word detection in a daemon thread."""
        self._running = True
        fn = self._neural_loop if self._neural else self._stt_loop
        t = threading.Thread(target=fn, args=(on_wake,), daemon=True, name="WakeWord")
        t.start()

    def stop(self):
        self._running = False

    # ── Neural path (openwakeword) ────────────────────────────────────────────

    def _neural_loop(self, on_wake: Callable):
        CHUNK      = 1_280   # 80 ms at 16 kHz — openwakeword prefers this size
        cooldown   = 0.0

        stream = self._pa.open(
            format=pyaudio.paInt16,
            channels=CHANNELS,
            rate=RATE,
            input=True,
            frames_per_buffer=CHUNK,
        )

        try:
            while self._running:
                raw = stream.read(CHUNK, exception_on_overflow=False)

                if self._active or time.time() < cooldown:
                    continue

                audio_np = np.frombuffer(raw, dtype=np.int16)

                try:
                    preds = self._model.predict(audio_np)  # type: ignore
                    for name, score in preds.items():
                        if isinstance(score, (int, float)) and score >= self.threshold:
                            cooldown = time.time() + 2.5
                            on_wake()
                            break
                except Exception:
                    continue

        finally:
            stream.stop_stream()
            stream.close()

    # ── STT fallback path ─────────────────────────────────────────────────────

    def _stt_loop(self, on_wake: Callable):
        """
        Listen in 3-second bursts via Google STT.
        If the wake word appears in the transcript → on_wake().
        """
        rec          = sr.Recognizer()
        rec.energy_threshold        = 250
        rec.dynamic_energy_threshold = True
        cooldown     = 0.0

        while self._running:
            if self._active or time.time() < cooldown:
                time.sleep(0.1)
                continue

            try:
                with sr.Microphone() as src:
                    audio = rec.listen(src, timeout=2, phrase_time_limit=3)
                text = rec.recognize_google(audio).lower()
                if self.wake_word in text or f"hey {self.wake_word}" in text:
                    cooldown = time.time() + 2.0
                    on_wake()
            except Exception:
                continue
