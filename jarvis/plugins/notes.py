"""
J.A.R.V.I.S. — Notes Plugin
Save, read, and delete personal notes.
Stored in data/notes.json — persists across sessions.
"""

import json
import os
from datetime import datetime

NOTES_FILE = "data/notes.json"


def _load() -> dict:
    os.makedirs("data", exist_ok=True)
    if os.path.exists(NOTES_FILE):
        try:
            with open(NOTES_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {}


def _save(notes: dict):
    os.makedirs("data", exist_ok=True)
    with open(NOTES_FILE, "w", encoding="utf-8") as f:
        json.dump(notes, f, indent=2, ensure_ascii=False)


class NotesPlugin:

    @staticmethod
    def take_note(title: str, content: str) -> str:
        """Save a note with a title."""
        notes = _load()
        key   = title.lower().strip().replace(" ", "_")
        notes[key] = {
            "title":   title,
            "content": content,
            "saved":   datetime.now().strftime("%Y-%m-%d %H:%M"),
        }
        _save(notes)
        return f"Note '{title}' saved, sir."

    @staticmethod
    def read_notes(keyword: str = "") -> str:
        """Read saved notes, optionally filtered by keyword."""
        notes = _load()
        if not notes:
            return "You have no saved notes yet, sir."

        if keyword:
            kw       = keyword.lower()
            filtered = {
                k: v for k, v in notes.items()
                if kw in k
                or kw in v.get("content", "").lower()
                or kw in v.get("title",   "").lower()
            }
        else:
            filtered = notes

        if not filtered:
            return f"No notes found matching '{keyword}', sir."

        # Return last 5 notes max (avoid wall of text in speech)
        recent = list(filtered.items())[-5:]
        lines  = [f"• {v.get('title', k)} ({v.get('saved','')}):\n  {v.get('content','')}"
                  for k, v in recent]
        return "Your notes:\n" + "\n".join(lines)

    @staticmethod
    def delete_note(keyword: str) -> str:
        """Delete a note by title keyword."""
        notes = _load()
        key   = keyword.lower().strip().replace(" ", "_")

        if key in notes:
            title = notes[key].get("title", key)
            del notes[key]
            _save(notes)
            return f"Note '{title}' deleted, sir."

        # Fuzzy match
        match = next(
            (k for k in notes
             if keyword.lower() in k
             or keyword.lower() in notes[k].get("title", "").lower()),
            None,
        )
        if match:
            title = notes[match].get("title", match)
            del notes[match]
            _save(notes)
            return f"Note '{title}' deleted, sir."

        return f"No note found matching '{keyword}', sir."
