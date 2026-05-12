"""
J.A.R.V.I.S. — Screen Vision Plugin  v1.0

"Analyse what's on my screen, JARVIS."
"What does this window say?"
"What am I looking at?"

Tiers:
  1. Ollama LLaVA / llava:13b (fully local GPU, no cost)
  2. Groq llama-3.2-90b-vision (cloud, fast, generous free tier)
  3. OpenAI GPT-4o vision (cloud, paid fallback)

Behaviour:
  • Takes a screenshot (Pillow)
  • Optionally crops to active window or a region
  • Base64-encodes the image
  • Sends to vision LLM with a user prompt
  • Returns a natural language description / analysis
"""

import base64
import io
import os
from typing import Optional

from PIL import ImageGrab, Image  # Pillow

# ── Vision backend detection ──────────────────────────────────────────────────

_OLLAMA_URL  = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
_GROQ_KEY    = os.getenv("GROQ_API_KEY", "")
_OPENAI_KEY  = os.getenv("OPENAI_API_KEY", "")

# Preferred Ollama vision model — user can override via env
_OLLAMA_VIS  = os.getenv("OLLAMA_VISION_MODEL", "llava:13b")


def _image_to_b64(img: Image.Image, max_side: int = 1280) -> str:
    """Resize (if needed) and base64-encode a PIL image as JPEG."""
    w, h = img.size
    scale = min(max_side / max(w, h), 1.0)
    if scale < 1.0:
        img = img.resize((int(w * scale), int(h * scale)), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return base64.b64encode(buf.getvalue()).decode()


def _ollama_vision(b64: str, prompt: str) -> Optional[str]:
    """Call Ollama LLaVA endpoint."""
    try:
        import requests
        resp = requests.post(
            f"{_OLLAMA_URL}/api/generate",
            json={
                "model": _OLLAMA_VIS,
                "prompt": prompt,
                "images": [b64],
                "stream": False,
            },
            timeout=60,
        )
        if resp.status_code == 200:
            return resp.json().get("response", "").strip()
    except Exception:
        pass
    return None


def _groq_vision(b64: str, prompt: str) -> Optional[str]:
    """Call Groq llama-3.2-90b-vision-preview."""
    if not _GROQ_KEY:
        return None
    try:
        import requests
        resp = requests.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {_GROQ_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": "llama-3.2-90b-vision-preview",
                "messages": [{
                    "role": "user",
                    "content": [
                        {"type": "text", "text": prompt},
                        {"type": "image_url", "image_url": {
                            "url": f"data:image/jpeg;base64,{b64}"
                        }},
                    ],
                }],
                "max_tokens": 1024,
            },
            timeout=30,
        )
        if resp.status_code == 200:
            return resp.json()["choices"][0]["message"]["content"].strip()
    except Exception:
        pass
    return None


def _openai_vision(b64: str, prompt: str) -> Optional[str]:
    """Call OpenAI GPT-4o vision."""
    if not _OPENAI_KEY:
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=_OPENAI_KEY)
        resp = client.chat.completions.create(
            model="gpt-4o",
            messages=[{
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {"type": "image_url", "image_url": {
                        "url": f"data:image/jpeg;base64,{b64}"
                    }},
                ],
            }],
            max_tokens=1024,
        )
        return resp.choices[0].message.content.strip()
    except Exception:
        pass
    return None


# ── Public API ────────────────────────────────────────────────────────────────

def analyse_screen(prompt: str = "Describe everything you see on this screen in detail.") -> str:
    """
    Take a full screenshot and analyse it with the best available vision model.

    Args:
        prompt: Natural language question / instruction about the screen.

    Returns:
        Vision model's response as a string.
    """
    try:
        img = ImageGrab.grab()
    except Exception as e:
        return f"Could not capture screen, sir: {e}"

    b64 = _image_to_b64(img)

    # Tier 1: local Ollama LLaVA
    result = _ollama_vision(b64, prompt)
    if result:
        return result

    # Tier 2: Groq vision
    result = _groq_vision(b64, prompt)
    if result:
        return result

    # Tier 3: OpenAI GPT-4o
    result = _openai_vision(b64, prompt)
    if result:
        return result

    return (
        "Screen vision is not available, sir. "
        "To enable it, install Ollama and pull 'llava:13b', "
        "or add GROQ_API_KEY to your .env file."
    )


def analyse_region(x1: int, y1: int, x2: int, y2: int,
                   prompt: str = "What is shown in this region of the screen?") -> str:
    """Analyse a specific rectangular region of the screen (pixel coordinates)."""
    try:
        img = ImageGrab.grab(bbox=(x1, y1, x2, y2))
    except Exception as e:
        return f"Could not capture region, sir: {e}"

    b64 = _image_to_b64(img)
    result = _ollama_vision(b64, prompt) or _groq_vision(b64, prompt) or _openai_vision(b64, prompt)
    return result or "Vision backend unavailable, sir."


def read_screen_text(prompt: str = "Extract and list all text visible on this screen.") -> str:
    """Specialised prompt for reading text from the screen (OCR-like via LLM)."""
    return analyse_screen(prompt)


def describe_active_window(prompt: str = "Describe what this application is showing and what the user appears to be doing.") -> str:
    """
    Try to capture only the active/foreground window.
    Falls back to full screenshot if win32gui is unavailable.
    """
    try:
        import win32gui
        hwnd = win32gui.GetForegroundWindow()
        rect = win32gui.GetWindowRect(hwnd)
        img = ImageGrab.grab(bbox=rect)
    except Exception:
        # Fallback: full screenshot
        img = ImageGrab.grab()

    b64 = _image_to_b64(img)
    result = _ollama_vision(b64, prompt) or _groq_vision(b64, prompt) or _openai_vision(b64, prompt)
    return result or "Vision backend unavailable, sir."


def save_annotated_screenshot(save_path: Optional[str] = None) -> str:
    """Take and save a screenshot, return the path."""
    try:
        img = ImageGrab.grab()
        if not save_path:
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            os.makedirs(desktop, exist_ok=True)
            from datetime import datetime
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_path = os.path.join(desktop, f"jarvis_screenshot_{ts}.png")
        img.save(save_path)
        return save_path
    except Exception as e:
        return f"Error saving screenshot: {e}"
