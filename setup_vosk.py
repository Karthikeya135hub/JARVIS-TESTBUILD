"""
J.A.R.V.I.S. — Vosk Model Downloader
Downloads the small English Vosk model (~40MB) automatically.
Run: python setup_vosk.py
"""

import os
import sys
import zipfile
import urllib.request

MODEL_URL  = "https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip"
MODEL_DIR  = "models"
MODEL_NAME = "vosk-model-small-en-us-0.15"
MODEL_PATH = os.path.join(MODEL_DIR, MODEL_NAME)
ZIP_PATH   = os.path.join(MODEL_DIR, "vosk-model.zip")


def _progress(block_num, block_size, total_size):
    downloaded = block_num * block_size
    if total_size > 0:
        pct = min(downloaded / total_size * 100, 100)
        bar = "█" * int(pct / 2) + "░" * (50 - int(pct / 2))
        mb  = downloaded / 1_000_000
        tot = total_size / 1_000_000
        print(f"\r  [{bar}] {pct:5.1f}%  {mb:.1f}/{tot:.1f} MB", end="", flush=True)


def download_model():
    if os.path.exists(MODEL_PATH):
        print(f"  [OK] Vosk model already present at '{MODEL_PATH}'. Skipping download.")
        return True

    print(f"  Downloading Vosk offline speech model (~40 MB)...")
    print(f"  Source: {MODEL_URL}\n")

    os.makedirs(MODEL_DIR, exist_ok=True)

    try:
        urllib.request.urlretrieve(MODEL_URL, ZIP_PATH, reporthook=_progress)
        print()  # newline after progress bar
    except Exception as e:
        print(f"\n  [ERROR] Download failed: {e}")
        print(
            "  You can download it manually:\n"
            f"  1. Go to: {MODEL_URL}\n"
            f"  2. Extract it into the 'models/' folder\n"
            f"  3. Rename so the path is: {MODEL_PATH}"
        )
        return False

    print("  Extracting...")
    try:
        with zipfile.ZipFile(ZIP_PATH, "r") as zf:
            zf.extractall(MODEL_DIR)
        os.remove(ZIP_PATH)
        print(f"  [OK] Model extracted to '{MODEL_PATH}'")
        return True
    except Exception as e:
        print(f"  [ERROR] Extraction failed: {e}")
        return False


if __name__ == "__main__":
    print()
    print("  ┌─────────────────────────────────────────────────────┐")
    print("  │   J.A.R.V.I.S.  —  Vosk Model Setup               │")
    print("  └─────────────────────────────────────────────────────┘")
    print()
    ok = download_model()
    print()
    if ok:
        print("  [READY] Offline speech recognition is set up.")
        print("  Jarvis will transcribe your voice without internet.")
    else:
        print("  [WARN] Offline STT not available. Jarvis will use")
        print("         OpenAI Whisper (internet) as fallback.")
    print()
    sys.exit(0 if ok else 1)
