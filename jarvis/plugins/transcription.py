"""
J.A.R.V.I.S. — Meeting / Call Transcription  v1.0

"JARVIS, start transcribing"
"Start recording the meeting"
"What did he say 2 minutes ago?"
"Stop transcription and save"
"Summarise the last 10 minutes"
"Show me the transcript"

Uses faster-whisper (already installed for main STT) to transcribe
the system audio or microphone continuously in the background.

Architecture:
  • Background thread records in 30-second chunks
  • Each chunk is transcribed with faster-whisper
  • Transcript stored in memory (rolling) and saved to Desktop file
  • Query anytime — JARVIS searches the rolling buffer

Note: Transcribes from *microphone* by default (works for in-person meetings,
      calls with headset/speakers, or if system audio loopback is set as default device).
      For pure system audio capture, set your audio loopback device as default mic
      in Windows Sound settings.
"""

import io
import os
import threading
import time
import wave
from collections import deque
from datetime import datetime
from pathlib import Path
from typing import Callable, Deque, Optional

import pyaudio
import numpy as np

# ── Constants ────────────────────────────────────────────────────────────────

RATE       = 16_000
CHANNELS   = 1
CHUNK_SECS = 30        # seconds per transcription chunk
FORMAT     = pyaudio.paInt16
MAX_SEGMENTS = 500     # rolling in-memory segment limit
SILENCE_THRESHOLD = 300  # RMS below this = silence, skip transcription

# ── Shared State ──────────────────────────────────────────────────────────────

_running    = False
_thread: Optional[threading.Thread] = None
_segments: Deque[dict] = deque(maxlen=MAX_SEGMENTS)
_lock       = threading.Lock()
_session_file: Optional[Path] = None
_speak_fn: Optional[Callable] = None
_start_time: Optional[float] = None

# ── faster-whisper (already installed) ───────────────────────────────────────

_whisper_model = None
_whisper_lock  = threading.Lock()


def _get_whisper():
    global _whisper_model
    with _whisper_lock:
        if _whisper_model is None:
            try:
                from faster_whisper import WhisperModel  # type: ignore
                _whisper_model = WhisperModel(
                    "base",          # "base" is fast enough for real-time; "large-v3" for accuracy
                    device="cuda",
                    compute_type="float16",
                )
            except Exception:
                try:
                    from faster_whisper import WhisperModel
                    _whisper_model = WhisperModel("base", device="cpu", compute_type="int8")
                except Exception:
                    _whisper_model = None
    return _whisper_model


# ── Audio + Transcription Loop ────────────────────────────────────────────────

def _transcribe_chunk(audio_bytes: bytes) -> str:
    """Transcribe a WAV bytes buffer using faster-whisper."""
    model = _get_whisper()
    if model is None:
        return ""
    try:
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wf:
            wf.setnchannels(CHANNELS)
            wf.setsampwidth(2)  # int16
            wf.setframerate(RATE)
            wf.writeframes(audio_bytes)
        buf.seek(0)
        segments, _ = model.transcribe(buf, language="en", beam_size=5, vad_filter=True)
        return " ".join(seg.text.strip() for seg in segments).strip()
    except Exception:
        return ""


def _rms(audio_bytes: bytes) -> float:
    arr = np.frombuffer(audio_bytes, dtype=np.int16).astype(np.float32)
    if len(arr) == 0:
        return 0.0
    return float(np.sqrt(np.mean(arr ** 2)))


def _recording_loop():
    global _running, _session_file, _start_time
    pa = pyaudio.PyAudio()
    stream = pa.open(
        format=FORMAT,
        channels=CHANNELS,
        rate=RATE,
        input=True,
        frames_per_buffer=1024,
    )

    try:
        while _running:
            frames = []
            for _ in range(int(RATE / 1024 * CHUNK_SECS)):
                if not _running:
                    break
                data = stream.read(1024, exception_on_overflow=False)
                frames.append(data)

            if not frames:
                continue

            audio_bytes = b"".join(frames)

            # Skip silent chunks
            if _rms(audio_bytes) < SILENCE_THRESHOLD:
                continue

            text = _transcribe_chunk(audio_bytes)
            if not text:
                continue

            now = datetime.now()
            elapsed = time.time() - (_start_time or time.time())
            minutes = int(elapsed // 60)
            seconds = int(elapsed % 60)
            timestamp_str = f"{minutes:02d}:{seconds:02d}"

            segment = {
                "timestamp": now.isoformat(),
                "elapsed":   timestamp_str,
                "text":      text,
            }

            with _lock:
                _segments.append(segment)
                # Append to session file
                if _session_file:
                    try:
                        with open(_session_file, "a", encoding="utf-8") as f:
                            f.write(f"[{timestamp_str}] {text}\n")
                    except Exception:
                        pass

    finally:
        stream.stop_stream()
        stream.close()
        pa.terminate()


# ── Public API ────────────────────────────────────────────────────────────────

def set_speak_fn(fn: Callable):
    global _speak_fn
    _speak_fn = fn


def start_transcription(label: str = "meeting") -> str:
    """
    Start background transcription from microphone.

    Args:
        label: Label for the session file (e.g. 'meeting', 'interview').

    Returns:
        Confirmation string.
    """
    global _running, _thread, _session_file, _start_time

    if _running:
        return "Transcription is already running, sir."

    # Create session file on Desktop
    desktop = Path(os.path.expanduser("~")) / "Desktop"
    desktop.mkdir(exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_label = "".join(c for c in label if c.isalnum() or c in " _-").strip() or "session"
    _session_file = desktop / f"jarvis_transcript_{safe_label}_{ts}.txt"
    _session_file.write_text(
        f"JARVIS Transcript — {label}\nStarted: {datetime.now().strftime('%A %d %B %Y, %H:%M')}\n"
        f"{'=' * 60}\n\n",
        encoding="utf-8",
    )

    _running    = True
    _start_time = time.time()
    with _lock:
        _segments.clear()

    _thread = threading.Thread(target=_recording_loop, daemon=True, name="TranscriptionLoop")
    _thread.start()

    return (
        f"Transcription started, sir. "
        f"Live transcript saving to Desktop as '{_session_file.name}'."
    )


def stop_transcription() -> str:
    """Stop background transcription."""
    global _running, _session_file
    if not _running:
        return "Transcription is not currently running, sir."

    _running = False
    path = str(_session_file) if _session_file else "Desktop"
    _session_file = None
    return f"Transcription stopped and saved to {path}, sir."


def get_recent_transcript(minutes: int = 5) -> str:
    """
    Return the transcript from the last N minutes.

    Args:
        minutes: How many minutes back to look.

    Returns:
        Formatted transcript string.
    """
    if not _running and not _segments:
        return "No transcription session is active, sir."

    cutoff = (datetime.now().timestamp() - minutes * 60)
    with _lock:
        recent = [
            s for s in _segments
            if datetime.fromisoformat(s["timestamp"]).timestamp() >= cutoff
        ]

    if not recent:
        return f"No speech detected in the last {minutes} minutes, sir."

    lines = [f"[{s['elapsed']}] {s['text']}" for s in recent]
    return f"Last {minutes} minutes of transcript:\n\n" + "\n".join(lines)


def search_transcript(keyword: str) -> str:
    """
    Search the transcript for a keyword or phrase.

    Args:
        keyword: Word or phrase to search for.

    Returns:
        Matching transcript lines.
    """
    with _lock:
        matches = [s for s in _segments if keyword.lower() in s["text"].lower()]

    if not matches:
        return f"No mention of '{keyword}' found in the transcript, sir."

    lines = [f"[{s['elapsed']}] {s['text']}" for s in matches]
    return f"Found {len(matches)} mention(s) of '{keyword}':\n\n" + "\n".join(lines)


def transcription_status() -> str:
    """Return current transcription status."""
    if not _running:
        return "Transcription is not active, sir."
    with _lock:
        count = len(_segments)
    elapsed = int(time.time() - (_start_time or time.time()))
    mins, secs = elapsed // 60, elapsed % 60
    file_name = _session_file.name if _session_file else "unknown"
    return (
        f"Transcription active — {mins:02d}:{secs:02d} elapsed, "
        f"{count} segment(s) captured. Saving to '{file_name}'."
    )


def get_full_transcript() -> str:
    """Return the complete transcript from the current session."""
    with _lock:
        all_segs = list(_segments)
    if not all_segs:
        return "No transcript available, sir."
    lines = [f"[{s['elapsed']}] {s['text']}" for s in all_segs]
    return "Full session transcript:\n\n" + "\n".join(lines)


def summarise_transcript() -> str:
    """
    Summarise the full transcript using the LLM.
    Returns a brief summary of what was discussed.
    """
    with _lock:
        all_segs = list(_segments)
    if not all_segs:
        return "No transcript to summarise, sir."

    full_text = " ".join(s["text"] for s in all_segs)
    if len(full_text) < 50:
        return "Not enough transcript content to summarise yet, sir."

    # Use Groq/Ollama for summarisation
    prompt = (
        "Summarise the following meeting/call transcript in a concise, professional manner. "
        "List the key points discussed, any decisions made, and any action items mentioned.\n\n"
        f"TRANSCRIPT:\n{full_text[:6000]}\n\nSUMMARY:"
    )

    groq_key = os.getenv("GROQ_API_KEY", "")
    if groq_key:
        try:
            import requests
            resp = requests.post(
                "https://api.groq.com/openai/v1/chat/completions",
                headers={"Authorization": f"Bearer {groq_key}", "Content-Type": "application/json"},
                json={
                    "model": "llama-3.3-70b-versatile",
                    "messages": [{"role": "user", "content": prompt}],
                    "max_tokens": 512,
                },
                timeout=30,
            )
            if resp.status_code == 200:
                return resp.json()["choices"][0]["message"]["content"].strip()
        except Exception:
            pass

    ollama_url = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
    ollama_model = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
    try:
        import requests
        resp = requests.post(
            f"{ollama_url}/api/generate",
            json={"model": ollama_model, "prompt": prompt, "stream": False},
            timeout=60,
        )
        if resp.status_code == 200:
            return resp.json().get("response", "").strip()
    except Exception:
        pass

    return "LLM not available for summarisation, sir. Raw transcript saved to Desktop."
