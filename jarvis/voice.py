"""
J.A.R.V.I.S. — Full-Duplex Voice Engine  v2.0

Architecture
────────────
• Always-on 16 kHz PyAudio callback stream feeds WebRTC VAD
• Streaming TTS via OpenAI PCM → direct PyAudio output (<100 ms first audio)
• Mid-sentence interrupt: VAD detects user voice while Jarvis talks → stops instantly
• Echo suppression: ignores the first 600 ms of each TTS burst
• STT: Google Speech Recognition (primary) → OpenAI Whisper (fallback)
• Mic is paused during active STT capture to avoid WASAPI device conflicts on Windows
"""

import io
import queue
import struct
import threading
import time
from typing import Callable, Optional

import pyaudio
import speech_recognition as sr
from openai import OpenAI

from config import (
    OPENAI_API_KEY,
    OPENAI_TTS_MODEL,
    OPENAI_TTS_VOICE,
    ENERGY_THRESHOLD,
    LISTEN_TIMEOUT,
    PHRASE_LIMIT,
)

# ── Audio constants ───────────────────────────────────────────────────────────
MIC_RATE  = 16_000    # Hz  — webrtcvad requires 8 / 16 / 32 kHz
MIC_CHUNK = 480       # frames — 30 ms at 16 kHz (webrtcvad supports 10/20/30 ms)
TTS_RATE  = 24_000    # Hz  — OpenAI PCM is always 24 kHz, mono, 16-bit
TTS_CHUNK = 2_048     # bytes per PyAudio write

# ── Optional WebRTC VAD ───────────────────────────────────────────────────────
try:
    import webrtcvad as _webrtcvad  # type: ignore
    _VAD_OK = True
except ImportError:
    _VAD_OK = False


class VoiceEngine:
    """Full-duplex voice: streaming TTS + real-time VAD interrupt + STT."""

    def __init__(self):
        self.client      = OpenAI(api_key=OPENAI_API_KEY)
        self._pa         = pyaudio.PyAudio()
        self._rec        = sr.Recognizer()
        self._rec.energy_threshold        = ENERGY_THRESHOLD
        self._rec.dynamic_energy_threshold = True

        self._mic_available = True

        # WebRTC VAD (aggressiveness: 0=least strict → 3=most; 2 is a good balance)
        self._vad = _webrtcvad.Vad(2) if _VAD_OK else None

        # Shared frame queue: mic callback → VAD monitor thread
        self._mic_q: queue.Queue[bytes] = queue.Queue(maxsize=400)

        # Always-on PyAudio input stream
        self._mic_stream: Optional[pyaudio.Stream] = None

        # Threading state
        self.is_speaking = threading.Event()   # set while TTS is actively playing
        self._stop_flag  = threading.Event()   # set to interrupt TTS mid-sentence

        self._init_mic()
        self._calibrate()

    # ── Microphone lifecycle ──────────────────────────────────────────────────

    def _init_mic(self):
        """Open an always-on 16 kHz callback stream for VAD."""
        try:
            self._mic_stream = self._pa.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=MIC_RATE,
                input=True,
                frames_per_buffer=MIC_CHUNK,
                stream_callback=self._mic_cb,
            )
            self._mic_stream.start_stream()
        except Exception:
            self._mic_available = False

    def _mic_cb(self, in_data, frame_count, time_info, status):
        """PyAudio callback — push frames into the VAD queue (drop oldest if full)."""
        if self._mic_q.full():
            try:
                self._mic_q.get_nowait()
            except queue.Empty:
                pass
        self._mic_q.put_nowait(bytes(in_data))
        return (None, pyaudio.paContinue)

    def _calibrate(self):
        """One-shot ambient noise calibration for speech recognition."""
        try:
            with sr.Microphone() as src:
                self._rec.adjust_for_ambient_noise(src, duration=1)
        except Exception:
            pass

    def _pause_mic(self):
        """Stop the VAD stream so sr.Microphone() can claim the device."""
        if self._mic_stream and self._mic_stream.is_active():
            try:
                self._mic_stream.stop_stream()
            except Exception:
                pass

    def _resume_mic(self):
        """Restart the VAD stream after STT capture finishes."""
        if self._mic_stream and not self._mic_stream.is_active():
            try:
                self._mic_stream.start_stream()
            except Exception:
                pass

    # ── Streaming TTS ─────────────────────────────────────────────────────────

    def speak(self, text: str):
        """
        Stream TTS from OpenAI in raw PCM format and write chunks directly to
        PyAudio output.  First audio plays in <100 ms.
        Stops mid-stream the instant _stop_flag is set (full-duplex interrupt).
        """
        if not text.strip():
            return

        self._stop_flag.clear()
        self.is_speaking.set()
        out: Optional[pyaudio.Stream] = None

        try:
            out = self._pa.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=TTS_RATE,
                output=True,
                frames_per_buffer=TTS_CHUNK,
            )

            # ── Primary: HTTP-streaming PCM (lowest latency) ──────────────────
            with self.client.audio.speech.with_streaming_response.create(
                model=OPENAI_TTS_MODEL,
                voice=OPENAI_TTS_VOICE,
                input=text,
                response_format="pcm",
            ) as resp:
                for chunk in resp.iter_bytes(chunk_size=TTS_CHUNK * 2):
                    if self._stop_flag.is_set():
                        break
                    if chunk:
                        out.write(chunk)

        except Exception:
            # ── Fallback 1: full PCM download then chunked play ───────────────
            try:
                raw = self.client.audio.speech.create(
                    model=OPENAI_TTS_MODEL,
                    voice=OPENAI_TTS_VOICE,
                    input=text,
                    response_format="pcm",
                ).content
                if out:
                    step = TTS_CHUNK * 2
                    for i in range(0, len(raw), step):
                        if self._stop_flag.is_set():
                            break
                        out.write(raw[i:i + step])
            except Exception:
                # ── Fallback 2: pyttsx3 offline TTS ──────────────────────────
                try:
                    import pyttsx3  # type: ignore
                    eng = pyttsx3.init()
                    eng.say(text)
                    eng.runAndWait()
                except Exception:
                    pass

        finally:
            if out:
                try:
                    out.stop_stream()
                    out.close()
                except Exception:
                    pass
            self.is_speaking.clear()
            self._stop_flag.clear()

    def interrupt(self):
        """Stop Jarvis mid-sentence instantly."""
        self._stop_flag.set()

    # ── VAD Interrupt Monitor ─────────────────────────────────────────────────

    def start_interrupt_monitor(self, on_interrupt: Callable):
        """
        Spawns a daemon thread that watches the mic VAD queue while Jarvis speaks.

        Logic:
          - TRIGGER consecutive 30 ms speech frames → fire interrupt
          - ECHO_DELAY second cooldown at start of each TTS burst (prevents
            Jarvis from hearing his own voice through speakers and self-interrupting)
        """
        def _loop():
            TRIGGER    = 6      # 6 × 30 ms = 180 ms sustained speech to trigger
            ECHO_DELAY = 0.6    # seconds to ignore after TTS starts
            speech_ct  = 0
            tts_start  = 0.0

            while True:
                # Not speaking — reset and idle
                if not self.is_speaking.is_set():
                    speech_ct = 0
                    tts_start = 0.0
                    time.sleep(0.02)
                    continue

                # Record when TTS started (first iteration only)
                if tts_start == 0.0:
                    tts_start = time.time()

                # Echo suppression window — drain frames without inspecting
                if time.time() - tts_start < ECHO_DELAY:
                    try:
                        self._mic_q.get(timeout=0.05)
                    except queue.Empty:
                        pass
                    continue

                # Get next frame
                try:
                    frame = self._mic_q.get(timeout=0.05)
                except queue.Empty:
                    speech_ct = max(0, speech_ct - 1)
                    continue

                # VAD classification
                is_speech = False
                if self._vad:
                    try:
                        is_speech = self._vad.is_speech(frame, MIC_RATE)
                    except Exception:
                        pass
                else:
                    # Energy-based fallback (no webrtcvad)
                    if len(frame) >= 2:
                        samples = struct.unpack(f"{len(frame) // 2}h", frame)
                        rms = (sum(s * s for s in samples) / len(samples)) ** 0.5
                        is_speech = rms > 900

                if is_speech:
                    speech_ct += 1
                    if speech_ct >= TRIGGER:
                        speech_ct = 0
                        tts_start = 0.0
                        self.interrupt()
                        on_interrupt()
                else:
                    speech_ct = max(0, speech_ct - 1)

        t = threading.Thread(target=_loop, daemon=True, name="VAD-Interrupt")
        t.start()

    # ── Speech-to-Text ────────────────────────────────────────────────────────

    def listen(
        self,
        timeout: int = LISTEN_TIMEOUT,
        phrase_limit: int = PHRASE_LIMIT,
    ) -> Optional[str]:
        """
        Capture one spoken utterance and return transcribed text (or None).
        Pauses the VAD stream to prevent WASAPI device conflicts on Windows.
        """
        if not self._mic_available:
            return None

        audio = None
        self._pause_mic()
        try:
            with sr.Microphone() as src:
                audio = self._rec.listen(
                    src,
                    timeout=timeout,
                    phrase_time_limit=phrase_limit,
                )
        except sr.WaitTimeoutError:
            return None
        except Exception:
            return None
        finally:
            self._resume_mic()

        # ── Google STT (primary: free + fast) ─────────────────────────────────
        try:
            return self._rec.recognize_google(audio)
        except sr.UnknownValueError:
            return None
        except sr.RequestError:
            pass

        # ── OpenAI Whisper (fallback: most accurate) ──────────────────────────
        try:
            wav = io.BytesIO(audio.get_wav_data())
            wav.name = "audio.wav"
            return self.client.audio.transcriptions.create(
                model="whisper-1",
                file=wav,
            ).text
        except Exception:
            return None

    # ── Cleanup ───────────────────────────────────────────────────────────────

    def cleanup(self):
        self._stop_flag.set()
        if self._mic_stream:
            try:
                self._mic_stream.stop_stream()
                self._mic_stream.close()
            except Exception:
                pass
        try:
            self._pa.terminate()
        except Exception:
            pass

