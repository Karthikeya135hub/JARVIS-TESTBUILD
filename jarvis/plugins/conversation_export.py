"""
J.A.R.V.I.S. — Conversation Export
Saves the current conversation to a readable text file on the Desktop.
Called from brain.py when the user says "export our conversation" etc.
"""

import os
from datetime import datetime
from typing import Optional


def export_conversation(messages: list[dict]) -> str:
    """
    Export the conversation history to a timestamped .txt file on the Desktop.
    `messages` is the brain's conversation history list of dicts with 'role'+'content'.
    """
    try:
        desktop   = os.path.join(os.path.expanduser("~"), "Desktop")
        os.makedirs(desktop, exist_ok=True)
        timestamp = datetime.now().strftime("%Y-%m-%d_%H-%M")
        filepath  = os.path.join(desktop, f"JARVIS_Conversation_{timestamp}.txt")

        with open(filepath, "w", encoding="utf-8") as f:
            f.write("=" * 72 + "\n")
            f.write(f"  J.A.R.V.I.S.  Conversation Log\n")
            f.write(f"  Exported: {datetime.now().strftime('%A, %d %B %Y  %H:%M')}\n")
            f.write("=" * 72 + "\n\n")

            for msg in messages:
                role    = msg.get("role", "")
                content = msg.get("content", "")
                if role == "system":
                    continue
                if not content or not isinstance(content, str):
                    continue

                label = "YOU" if role == "user" else "JARVIS"
                f.write(f"[{label}]\n{content.strip()}\n\n")
                f.write("-" * 60 + "\n\n")

        return f"Conversation saved to your Desktop as 'JARVIS_Conversation_{timestamp}.txt', sir."

    except Exception as e:
        return f"Could not export conversation: {e}"
