"""
J.A.R.V.I.S. — Configuration  (Full Duplex Edition v2.0)
All settings loaded from environment variables (.env file).
"""

import os
from dotenv import load_dotenv

load_dotenv()
# ── Ollama (local GPU LLM — zero latency, free, offline) ───────────────────────
# Install: https://ollama.com  then run: ollama pull qwen2.5:14b
# Set OLLAMA_MODEL to empty string to disable and use Groq/OpenAI instead
OLLAMA_MODEL: str    = os.getenv("OLLAMA_MODEL", "qwen2.5:14b")
OLLAMA_BASE_URL: str = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")

# ── Kokoro TTS (local GPU neural voice — free, human-quality) ──────────────────
# Install: pip install kokoro soundfile torch
# Best JARVIS-like voices: am_echo | af_heart | am_adam
KOKORO_VOICE: str = os.getenv("KOKORO_VOICE", "bm_george")

# ── Always-Listening Mode ──────────────────────────────────────────────────
# True = no wake word needed, Jarvis listens continuously (cinematic mode)
# False = say "Jarvis" to wake (power-saving mode)
ALWAYS_LISTENING: bool = os.getenv("ALWAYS_LISTENING", "true").lower() == "true"

# ── OpenAI (optional — used for AI brain AND high-quality TTS voice) ───────────
OPENAI_API_KEY: str   = os.getenv("OPENAI_API_KEY", "")
OPENAI_MODEL: str     = os.getenv("OPENAI_MODEL", "gpt-4o")
OPENAI_TTS_VOICE: str = os.getenv("OPENAI_TTS_VOICE", "onyx")
OPENAI_TTS_MODEL: str = "tts-1-hd"

# ── Edge TTS (free neural voice — used when OPENAI_API_KEY is not set) ────────
# Best JARVIS-like voices: en-GB-RyanNeural | en-US-GuyNeural | en-GB-ThomasNeural
EDGE_TTS_VOICE: str = os.getenv("EDGE_TTS_VOICE", "en-GB-RyanNeural")

# ── Groq (free alternative AI brain — https://console.groq.com) ──────────────
# Sign up free, no card needed. If set, Groq is used instead of OpenAI for the brain.
# TTS will fall back to offline pyttsx3 voice (free but robotic).
GROQ_API_KEY: str  = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL: str    = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")
GROQ_BASE_URL: str = "https://api.groq.com/openai/v1"

# ── Picovoice Porcupine (optional — best wake word engine) ───────────────────
# Free key at: https://console.picovoice.ai
PORCUPINE_ACCESS_KEY: str = os.getenv("PORCUPINE_ACCESS_KEY", "")

# ── ElevenLabs (optional — premium streaming voice) ───────────────────────────
ELEVENLABS_API_KEY: str  = os.getenv("ELEVENLABS_API_KEY", "")
ELEVENLABS_VOICE_ID: str = os.getenv("ELEVENLABS_VOICE_ID", "")

# ── Persona ───────────────────────────────────────────────────────────────────
JARVIS_NAME: str = "Jarvis"
USER_NAME: str   = os.getenv("USER_NAME", "sir")
WAKE_WORD: str   = os.getenv("WAKE_WORD", "jarvis").lower()

# ── Memory ────────────────────────────────────────────────────────────────────
MEMORY_FILE: str = os.getenv("MEMORY_FILE", "data/memory.json")
MAX_HISTORY: int = int(os.getenv("MAX_HISTORY", "30"))

# ── Audio / STT ───────────────────────────────────────────────────────────────
VOSK_MODEL_PATH: str        = os.getenv("VOSK_MODEL_PATH", "models/vosk-model-small-en-us-0.15")
SAMPLE_RATE: int             = 16000
CHUNK_SIZE: int              = 1024
VAD_AGGRESSIVENESS: int      = 2       # 0 = least, 3 = most aggressive
STT_SILENCE_DURATION: float  = 0.7    # seconds of silence = end of utterance (lower = snappier)

# ── Messaging (optional) ──────────────────────────────────────────────────────
EMAIL_ADDRESS: str      = os.getenv("EMAIL_ADDRESS", "")
EMAIL_APP_PASSWORD: str = os.getenv("EMAIL_APP_PASSWORD", "")
SMTP_HOST: str          = os.getenv("SMTP_HOST", "smtp.gmail.com")
SMTP_PORT: int          = int(os.getenv("SMTP_PORT", "465"))
