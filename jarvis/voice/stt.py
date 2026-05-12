"""
J.A.R.V.I.S. — Speech-to-Text Engine  v3.0  (GPU Edition)
Priority:
  1. faster-whisper large-v3  — CUDA GPU, ~0.2s transcription, best accuracy
  2. Vosk                     — offline CPU fallback
  3. OpenAI Whisper API       — cloud fallback
"""

import collections
import io
import json
import threading
import wave
from typing import Optional

import pyaudio
import webrtcvad

from config import VOSK_MODEL_PATH, SAMPLE_RATE, OPENAI_API_KEY, STT_SILENCE_DURATION


class STTEngine:
    FRAME_MS    = 30
    FRAME_SIZE  = int(SAMPLE_RATE * 30 / 1000)    # samples per 30ms frame
    FRAME_BYTES = int(SAMPLE_RATE * 30 / 1000) * 2  # bytes (int16 = 2 bytes)

    def __init__(self):
        self._whisper_model = self._init_faster_whisper()
        self._vosk_model    = None if self._whisper_model else self._init_vosk()
        self._openai        = None

        if not self._whisper_model and not self._vosk_model and OPENAI_API_KEY:
            from openai import OpenAI
            self._openai = OpenAI(api_key=OPENAI_API_KEY)

        if self._whisper_model:
            engine = "faster-whisper large-v3  (CUDA GPU ⚡)"
        elif self._vosk_model:
            engine = "Vosk  (CPU offline)"
        elif self._openai:
            engine = "OpenAI Whisper  (cloud)"
        else:
            engine = "NONE — no STT available"
        print(f"  [STT] Engine → {engine}")

    # ── Init ─────────────────────────────────────────────────────────────────

    def _init_faster_whisper(self):
        """Load faster-whisper on GPU (float16) or CPU (int8) fallback."""
        try:
            from faster_whisper import WhisperModel
            try:
                model = WhisperModel(
                    "large-v3",
                    device="cuda",
                    compute_type="float16",
                    download_root="models",
                )
                print("  [STT] faster-whisper loaded on CUDA GPU ⚡")
            except Exception:
                model = WhisperModel(
                    "large-v3",
                    device="cpu",
                    compute_type="int8",
                    download_root="models",
                )
                print("  [STT] faster-whisper loaded on CPU (no CUDA)")
            return model
        except ImportError:
            return None

    def _init_vosk(self):
        try:
            import os
            from vosk import Model
            if os.path.exists(VOSK_MODEL_PATH):
                return Model(VOSK_MODEL_PATH)
        except ImportError:
            pass
        return None

    # ── Public ────────────────────────────────────────────────────────────────

    def listen_and_transcribe(self, stop_event: Optional[threading.Event] = None) -> Optional[str]:
        """Record speech until silence detected, then transcribe and return text."""
        frames = self._record(stop_event)
        if not frames:
            return None
        audio_bytes = b"".join(frames)

        if self._whisper_model:
            result = self._transcribe_faster_whisper(audio_bytes)
            if result:
                return result

        if self._vosk_model:
            result = self._transcribe_vosk(audio_bytes)
            if result:
                return result

        if self._openai:
            return self._transcribe_whisper_api(audio_bytes)

        return None

    # ── Recording with VAD ────────────────────────────────────────────────────

    def _record(self, stop_event: Optional[threading.Event]) -> list:
        """Record audio frames using Voice Activity Detection. Returns PCM frame list."""
        vad           = webrtcvad.Vad(2)
        silence_limit = int(STT_SILENCE_DURATION * 1000 / self.FRAME_MS)
        ring          = collections.deque(maxlen=10)
        pa            = pyaudio.PyAudio()
        try:
            stream = pa.open(
                format=pyaudio.paInt16,
                channels=1,
                rate=SAMPLE_RATE,
                input=True,
                frames_per_buffer=self.FRAME_SIZE,
            )
        except OSError:
            pa.terminate()
            return []


        frames     = []
        triggered  = False
        silent_cnt = 0
        max_frames = int(30_000 / self.FRAME_MS)  # 30 second hard limit

        try:
            while len(frames) < max_frames:
                if stop_event and stop_event.is_set():
                    return []

                frame = stream.read(self.FRAME_SIZE, exception_on_overflow=False)

                is_speech = False
                try:
                    is_speech = vad.is_speech(frame, SAMPLE_RATE)
                except Exception:
                    pass

                if not triggered:
                    ring.append((frame, is_speech))
                    voiced = sum(1 for _, s in ring if s)
                    if voiced > 0.8 * ring.maxlen:
                        triggered = True
                        frames    = [f for f, _ in ring]
                else:
                    frames.append(frame)
                    if not is_speech:
                        silent_cnt += 1
                        if silent_cnt >= silence_limit:
                            break
                    else:
                        silent_cnt = 0
        finally:
            stream.close()
            pa.terminate()

        return frames if triggered else []

    # ── Transcription ─────────────────────────────────────────────────────────

    def _transcribe_faster_whisper(self, audio_bytes: bytes) -> Optional[str]:
        """GPU-accelerated transcription — ~0.2s on RTX 5070."""
        import numpy as np
        try:
            audio_np = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32) / 32768.0
            segments, _ = self._whisper_model.transcribe(
                audio_np,
                language="en",
                beam_size=5,
                vad_filter=True,
                vad_parameters={"min_silence_duration_ms": 300},
            )
            text = " ".join(s.text.strip() for s in segments).strip()
            return text if text else None
        except Exception as e:
            print(f"  [STT] faster-whisper error: {e}")
            return None

    def _transcribe_vosk(self, audio_bytes: bytes) -> Optional[str]:
        from vosk import KaldiRecognizer
        rec = KaldiRecognizer(self._vosk_model, SAMPLE_RATE)
        rec.AcceptWaveform(audio_bytes)
        result = json.loads(rec.FinalResult())
        text   = result.get("text", "").strip()
        return text or None

    def _transcribe_whisper_api(self, audio_bytes: bytes) -> Optional[str]:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(SAMPLE_RATE)
            wf.writeframes(audio_bytes)
        buf.seek(0)
        buf.name = "audio.wav"
        try:
            t = self._openai.audio.transcriptions.create(model="whisper-1", file=buf)
            return t.text.strip() or None
        except Exception:
            return None
