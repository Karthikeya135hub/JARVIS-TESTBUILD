"""
J.A.R.V.I.S. — Dictation
Types spoken text at the current cursor position.
Uses clipboard paste for reliable Unicode support (much better than keyboard simulation).

Usage: "Jarvis, type this for me: Dear sir, I hope this letter finds you well."
       "Jarvis, dictate: Project deadline is Friday."

No extra packages strictly required (uses pyperclip if available, PowerShell otherwise).
"""

import subprocess
import time


class Dictation:

    @staticmethod
    def type_as_text(text: str) -> str:
        """
        Type text at the current cursor position.
        Method 1: pyperclip + Ctrl+V  (fast, Unicode-safe, preferred)
        Method 2: PowerShell SendKeys  (fallback)
        """
        if not text or not text.strip():
            return "No text to type, sir."

        # ── Method 1: clipboard paste ─────────────────────────────────────────
        try:
            import pyperclip
            import pyautogui

            # Save original clipboard content
            original = ""
            try:
                original = pyperclip.paste()
            except Exception:
                pass

            pyperclip.copy(text)
            time.sleep(0.3)
            pyautogui.hotkey("ctrl", "v")
            time.sleep(0.2)

            # Restore original clipboard
            if original:
                try:
                    pyperclip.copy(original)
                except Exception:
                    pass

            return f"Typed {len(text)} character{'s' if len(text) != 1 else ''} at the cursor, sir."

        except ImportError:
            pass

        # ── Method 2: PowerShell SendKeys fallback ───────────────────────────
        try:
            # Escape special SendKeys characters: + ^ % ~ { } [ ] ( )
            _ESCAPE_CHARS = set("+(^%~{}[])")
            safe_chars = []
            for ch in text[:500]:
                if ch in _ESCAPE_CHARS:
                    safe_chars.append(f"{{{ch}}}")
                else:
                    safe_chars.append(ch)
            safe_text = "".join(safe_chars)

            ps = (
                "Add-Type -AssemblyName System.Windows.Forms; "
                f"[System.Windows.Forms.SendKeys]::SendWait(\"{safe_text}\")"
            )
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True,
                timeout=15,
            )
            return f"Typed text at the cursor, sir."

        except Exception as e:
            return f"Dictation failed: {e}"

    @staticmethod
    def set_clipboard(text: str) -> str:
        """Put text on the clipboard for the user to paste manually."""
        try:
            import pyperclip
            pyperclip.copy(text)
            return f"Text copied to clipboard ({len(text)} chars). Press Ctrl+V to paste, sir."
        except ImportError:
            try:
                ps = f"Set-Clipboard -Value \"{text[:2000].replace(chr(34), chr(39))}\""
                subprocess.run(
                    ["powershell", "-NoProfile", "-Command", ps],
                    capture_output=True, timeout=5,
                )
                return "Text copied to clipboard. Press Ctrl+V to paste, sir."
            except Exception as e:
                return f"Clipboard copy failed: {e}"
