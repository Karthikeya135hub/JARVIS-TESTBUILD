@echo off
title J.A.R.V.I.S.  GPU Elite Edition v3.0  —  Installer
color 0B

echo.
echo  ══════════════════════════════════════════════════════════════
echo   J.A.R.V.I.S.  GPU Elite Edition  v3.0  —  Setup
echo   RTX 5070 optimised  ·  Ollama  ·  Whisper GPU  ·  Kokoro
echo  ══════════════════════════════════════════════════════════════
echo.

REM ── Python check ─────────────────────────────────────────────────────────
python --version >nul 2>&1
if errorlevel 1 (
    echo  [ERROR] Python is not installed or not in PATH.
    echo          Download Python 3.11+ from https://python.org
    echo          IMPORTANT: Check "Add Python to PATH" during install.
    pause & exit /b 1
)
echo  [OK] Python detected.

REM ── .env setup ───────────────────────────────────────────────────────────
if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo  [INFO] Created .env from template.
) else (
    echo  [OK] .env already exists.
)

REM ── Upgrade pip ──────────────────────────────────────────────────────────
echo.
echo  [1/6] Upgrading pip...
python -m pip install --upgrade pip --quiet

REM ── PyTorch CUDA (RTX 5070 needs CUDA 12.8) ──────────────────────────────
echo  [2/6] Installing PyTorch with CUDA 12.8 support (RTX 5070)...
echo        This may take 3-5 minutes (~2.5GB download)...
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu128

REM ── pipwin for PyAudio (Windows needs it) ────────────────────────────────
echo  [3/6] Installing PyAudio...
pip install pipwin --quiet
pipwin install pyaudio --quiet
if errorlevel 1 (
    echo  [WARN] pipwin pyaudio failed. Trying pre-built wheel...
    pip install pyaudio --quiet
)

REM ── Main dependencies ────────────────────────────────────────────────────
echo  [4/6] Installing all dependencies (may take 2-3 minutes)...
pip install -r requirements.txt
pip install feedparser pynvml deep-translator sympy send2trash
pip install spotipy icalendar cryptography pyperclip
pip install speedtest-cli "qrcode[pil]"
pip install playwright pymupdf python-docx
pip install chromadb
pip install pystray
python -m playwright install chromium

REM ── Download Vosk offline STT model (fallback) ────────────────────────────
echo  [5/6] Downloading offline speech recognition fallback model...
python setup_vosk.py

REM ── Ollama prompt ────────────────────────────────────────────────────────
echo.
echo  [6/6] Ollama setup (local AI brain — zero latency)...
ollama --version >nul 2>&1
if errorlevel 1 (
    echo.
    echo  ┌──────────────────────────────────────────────────────────────┐
    echo  │  ACTION REQUIRED: Install Ollama for local GPU AI           │
    echo  │                                                              │
    echo  │  1. Go to: https://ollama.com                               │
    echo  │  2. Download and install Ollama for Windows                  │
    echo  │  3. Open a NEW terminal and run:                            │
    echo  │       ollama pull qwen2.5:14b                               │
    echo  │                                                              │
    echo  │  Without Ollama, Jarvis will use Groq (cloud, free).        │
    echo  └──────────────────────────────────────────────────────────────┘
) else (
    echo  [OK] Ollama detected. Pulling qwen2.5:14b model...
    echo       This is a ~9GB download — grab a coffee.
    ollama pull qwen2.5:14b
    echo  [OK] Ollama model ready.
)

echo.
echo  ══════════════════════════════════════════════════════════════
echo   Setup complete!
echo.
echo   JARVIS is now GPU-powered:
echo     - Brain   : Ollama qwen2.5:14b  (local, zero latency)
echo     - STT     : faster-whisper large-v3  (GPU, ~0.2s)
echo     - TTS     : Kokoro am_echo  (GPU, human-quality)
echo     - Proactive: monitors CPU, RAM, battery, disk
echo     - Mode    : Always-listening  (no wake word needed!)
echo.
echo   OPTIONAL: Add GROQ_API_KEY to .env as fallback if Ollama
echo             is offline.
echo.
echo   Run:  RUN_JARVIS.bat       (terminal mode)
echo         RUN_JARVIS_HUD.bat   (Iron Man HUD)
echo  ══════════════════════════════════════════════════════════════
echo.

REM ── Create convenience launchers ────────────────────────────────────────
echo @echo off > RUN_JARVIS.bat
echo title J.A.R.V.I.S. GPU Elite Edition >> RUN_JARVIS.bat
echo python main.py >> RUN_JARVIS.bat
echo echo. >> RUN_JARVIS.bat
echo pause >> RUN_JARVIS.bat

echo @echo off > RUN_JARVIS_HUD.bat
echo title J.A.R.V.I.S. Iron Man HUD >> RUN_JARVIS_HUD.bat
echo python main_gui.py >> RUN_JARVIS_HUD.bat
echo echo. >> RUN_JARVIS_HUD.bat
echo pause >> RUN_JARVIS_HUD.bat

pause

