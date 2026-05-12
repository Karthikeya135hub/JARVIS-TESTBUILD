"""
J.A.R.V.I.S. — Streaming TTS Engine  v4.0  (GPU Edition)
Voice priority (highest quality first):
  1. OpenAI TTS     — paid, ultra-smooth, deep “onyx” voice
  2. Kokoro TTS     — FREE, GPU-accelerated, human-quality offline voice
  3. Edge TTS       — FREE, Microsoft neural voices, near-human quality (cloud)
  4. pyttsx3        — fully offline fallback (robotic, no internet needed)

Best Jarvis voice: bm_george (British male, deep, calm)
"""

import asyncio
import os
import tempfile
import threading
from typing import Iterator, Optional

import pygame

from config import (
    OPENAI_API_KEY, OPENAI_TTS_MODEL, OPENAI_TTS_VOICE,
    EDGE_TTS_VOICE, KOKORO_VOICE,
)


def _run_async(coro):
    """Run an async coroutine safely from any thread."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


class TTSEngine:
    _SENTENCE_ENDS = frozenset(".!?")

    def __init__(self):
        self._client      = None
        self._kokoro_ok   = False
        self._kokoro_pipe = None
        self._edge_ok     = False
        self._speaking    = threading.Event()
        self._stop_event  = threading.Event()
        self._muted       = False
        self._init_openai()
        threading.Thread(target=self._init_kokoro, daemon=True, name="KokoroInit").start()
        self._init_edge()
        self._init_pygame()

        if self._client:
            mode = f"OpenAI TTS ({OPENAI_TTS_VOICE})"
        elif self._edge_ok:
            mode = f"Edge TTS — {EDGE_TTS_VOICE}  (Kokoro loading in background…)"
        else:
            mode = "pyttsx3  (Kokoro loading in background…)"
        print(f"  [TTS] Engine → {mode}")

    # ── Init ──────────────────────────────────────────────────────────────────

    def _init_openai(self):
        if OPENAI_API_KEY:
            from openai import OpenAI
            self._client = OpenAI(api_key=OPENAI_API_KEY)

    def _init_edge(self):
        try:
            import edge_tts  # noqa
            self._edge_ok = True
        except ImportError:
            self._edge_ok = False

    def _init_kokoro(self):
        """Load Kokoro TTS pipeline on GPU if available."""
        try:
            from kokoro import KPipeline
            import torch
            device = "cuda" if torch.cuda.is_available() else "cpu"
            self._kokoro_pipe = KPipeline(lang_code="a", device=device)
            # Pre-download the voice model so first speak() is instant
            try:
                for _ in self._kokoro_pipe(".", voice=KOKORO_VOICE, speed=1.0, split_pattern=None):
                    break
            except Exception:
                pass
            self._kokoro_ok   = True
            print(f"  [TTS] Kokoro loaded on {device.upper()} ⚡")
        except Exception:
            self._kokoro_ok   = False
            self._kokoro_pipe = None

    def _init_pygame(self):
        try:
            pygame.mixer.pre_init(frequency=22050, size=-16, channels=1, buffer=512)
            pygame.mixer.init()
        except Exception:
            try:
                pygame.mixer.init()
            except Exception:
                pass

    # ── Public API ────────────────────────────────────────────────────────────

    @property
    def is_speaking(self) -> bool:
        return self._speaking.is_set()

    @property
    def is_muted(self) -> bool:
        return self._muted

    def toggle_mute(self):
        """Toggle mute on/off — when muted, speak() returns immediately without audio."""
        self._muted = not self._muted
        if self._muted:
            self.stop()  # cut off any current speech
        return self._muted

    def stop(self):
        """Stop playback immediately (used for interruption)."""
        self._stop_event.set()
        try:
            pygame.mixer.music.stop()
            pygame.mixer.stop()
        except Exception:
            pass
        self._speaking.clear()

    def speak(self, text: str):
        """Speak a full text string synchronously."""
        if not text.strip() or self._muted:
            return
        self._stop_event.clear()
        self._speaking.set()
        try:
            self._play_chunk(text)
        finally:
            self._speaking.clear()

    def speak_streaming(self, token_iter: Iterator[str]):
        """
        Consume a token iterator from GPT streaming.
        Accumulates tokens until a sentence boundary, then speaks each chunk
        immediately — giving human-like low-latency response.
        Supports mid-stream interruption.
        """
        if self._muted:
            # Drain iterator silently so the brain still processes the full response
            for _ in token_iter:
                pass
            return
        self._stop_event.clear()
        self._speaking.set()
        buf = ""
        try:
            for token in token_iter:
                if self._stop_event.is_set():
                    break
                buf += token
                if buf.rstrip() and buf.rstrip()[-1] in self._SENTENCE_ENDS:
                    self._play_chunk(buf.strip())
                    buf = ""
                    if self._stop_event.is_set():
                        break
            if buf.strip() and not self._stop_event.is_set():
                self._play_chunk(buf.strip())
        finally:
            self._speaking.clear()

    # ── Internal ──────────────────────────────────────────────────────────────

    def _play_chunk(self, text: str):
        if self._stop_event.is_set() or not text.strip():
            return

        tmp_path: Optional[str] = None
        try:
            # ── Tier 1: OpenAI TTS ────────────────────────────────────────────
            if self._client:
                resp = self._client.audio.speech.create(
                    model=OPENAI_TTS_MODEL,
                    voice=OPENAI_TTS_VOICE,
                    input=text,
                    response_format="mp3",
                )
                fd, tmp_path = tempfile.mkstemp(suffix=".mp3")
                os.close(fd)
                with open(tmp_path, "wb") as f:
                    f.write(resp.content)
                if not self._stop_event.is_set():
                    self._pygame_play(tmp_path)
                return

            # ── Tier 2: Kokoro GPU TTS ─────────────────────────────────────
            if self._kokoro_ok and not self._stop_event.is_set():
                import numpy as np
                import soundfile as sf
                try:
                    generator = self._kokoro_pipe(
                        text,
                        voice=KOKORO_VOICE,
                        speed=1.0,
                        split_pattern=None,  # we already chunk at sentence level
                    )
                    fd, tmp_path = tempfile.mkstemp(suffix=".wav")
                    os.close(fd)
                    audio_chunks = []
                    sample_rate  = 24000
                    for _, _, audio in generator:
                        if self._stop_event.is_set():
                            break
                        audio_chunks.append(audio)
                    if audio_chunks and not self._stop_event.is_set():
                        combined = np.concatenate(audio_chunks)
                        sf.write(tmp_path, combined, sample_rate)
                        self._pygame_play(tmp_path)
                    return
                except Exception as e:
                    print(f"  [TTS] Kokoro error: {e} — falling through")

            # ── Tier 3: Edge TTS (free Microsoft neural voice) ────────────────
            if self._edge_ok and not self._stop_event.is_set():
                import edge_tts
                fd, tmp_path = tempfile.mkstemp(suffix=".mp3")
                os.close(fd)

                async def _generate():
                    tts = edge_tts.Communicate(text, EDGE_TTS_VOICE)
                    await tts.save(tmp_path)

                _run_async(_generate())
                if not self._stop_event.is_set():
                    self._pygame_play(tmp_path)
                return

        except Exception:
            pass  # fall through to pyttsx3
        finally:
            if tmp_path:
                try:
                    os.unlink(tmp_path)
                except OSError:
                    pass

        # ── Tier 3: pyttsx3 offline ───────────────────────────────────────────
        self._speak_offline(text)

    def _pygame_play(self, path: str):
        """Load and play an mp3 via pygame, blocking until done or stopped."""
        if self._stop_event.is_set():
            return
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy() and not self._stop_event.is_set():
                pygame.time.Clock().tick(20)
            pygame.mixer.music.stop()
            try:
                pygame.mixer.music.unload()
            except Exception:
                pass
        except Exception:
            pass

    def _speak_offline(self, text: str):
        """pyttsx3 fallback — always available, robotic voice."""
        try:
            import pyttsx3
            e = pyttsx3.init()
            e.say(text)
            e.runAndWait()
            e.stop()
        except Exception:
            pass
