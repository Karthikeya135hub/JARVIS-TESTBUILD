"""
J.A.R.V.I.S. — Screen Reader (Vision AI)
Takes a screenshot and analyzes it using available vision AI.

Priority:
  1. OpenAI GPT-4o vision  (if OPENAI_API_KEY set)
  2. Ollama llava           (if Ollama running with llava model)
  3. Graceful message       (tells user how to enable it)
"""

import base64
import io


class ScreenReader:

    @staticmethod
    def read_screen(question: str = "Describe what is on my screen.") -> str:
        """Screenshot → vision AI → spoken description."""
        try:
            import pyautogui
            from PIL import Image

            # Take screenshot and resize for API efficiency
            screenshot = pyautogui.screenshot()
            screenshot.thumbnail((1280, 720), Image.LANCZOS)

            buf = io.BytesIO()
            screenshot.save(buf, format="PNG")
            buf.seek(0)
            img_b64 = base64.b64encode(buf.read()).decode("utf-8")

        except Exception as e:
            return f"Could not capture screenshot: {e}"

        from config import OPENAI_API_KEY

        # ── Tier 1: OpenAI GPT-4o Vision ──────────────────────────────────────
        if OPENAI_API_KEY:
            try:
                from openai import OpenAI
                client   = OpenAI(api_key=OPENAI_API_KEY)
                response = client.chat.completions.create(
                    model="gpt-4o",
                    messages=[{
                        "role": "user",
                        "content": [
                            {
                                "type": "text",
                                "text": (
                                    f"You are JARVIS. Answer concisely in 1-3 sentences. "
                                    f"Question about the screen: {question}"
                                ),
                            },
                            {
                                "type": "image_url",
                                "image_url": {
                                    "url":    f"data:image/png;base64,{img_b64}",
                                    "detail": "low",
                                },
                            },
                        ],
                    }],
                    max_tokens=250,
                )
                return response.choices[0].message.content.strip()
            except Exception as e:
                pass  # Fall through to Ollama

        # ── Tier 2: Ollama llava (local vision model) ─────────────────────────
        try:
            import urllib.request
            import json as _json

            payload = _json.dumps({
                "model":   "llava",
                "messages": [{
                    "role":    "user",
                    "content": f"Answer in 1-3 sentences: {question}",
                    "images":  [img_b64],
                }],
                "stream": False,
            }).encode()

            req = urllib.request.Request(
                "http://localhost:11434/api/chat",
                data=payload,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=15) as r:
                result = _json.loads(r.read())
                return result["message"]["content"].strip()
        except Exception:
            pass

        # ── Tier 3: No vision available ───────────────────────────────────────
        return (
            "Screen reading requires vision AI, sir. "
            "Either set OPENAI_API_KEY in .env, "
            "or run: ollama pull llava  to enable local vision."
        )
