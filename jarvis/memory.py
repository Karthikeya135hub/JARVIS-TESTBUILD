"""
J.A.R.V.I.S. — Long-Term Memory System
Persists conversation history, user profile, and stored facts to disk.
"""

import json
import os
from datetime import datetime
from typing import Any, Optional


class Memory:
    def __init__(self, filepath: str = "data/memory.json"):
        self.filepath = filepath
        os.makedirs(os.path.dirname(filepath), exist_ok=True)
        self.data = self._load()

    # ── Persistence ──────────────────────────────────────────────────────────

    def _load(self) -> dict:
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                pass
        return {
            "user": {},
            "facts": {},
            "conversation_history": [],
            "created_at": datetime.now().isoformat(),
        }

    def save(self):
        with open(self.filepath, "w", encoding="utf-8") as f:
            json.dump(self.data, f, indent=2, ensure_ascii=False)

    # ── User Profile ─────────────────────────────────────────────────────────

    def set_user_info(self, key: str, value: Any):
        self.data["user"][key] = value
        self.data["user"]["last_updated"] = datetime.now().isoformat()
        self.save()

    def get_user_info(self, key: Optional[str] = None) -> Any:
        if key:
            return self.data["user"].get(key)
        return self.data["user"]

    # ── Long-Term Facts ───────────────────────────────────────────────────────

    def remember(self, key: str, value: Any):
        """Store a named fact in long-term memory."""
        self.data["facts"][key] = {
            "value": value,
            "stored_at": datetime.now().isoformat(),
        }
        self.save()

    def recall(self, key: Optional[str] = None) -> Any:
        """Retrieve one fact or all facts."""
        if key:
            fact = self.data["facts"].get(key)
            return fact["value"] if fact else None
        return {k: v["value"] for k, v in self.data["facts"].items()}

    # ── Conversation History ──────────────────────────────────────────────────

    def add_conversation(self, role: str, content: str, max_history: int = 20):
        self.data["conversation_history"].append(
            {
                "role": role,
                "content": content,
                "timestamp": datetime.now().isoformat(),
            }
        )
        if len(self.data["conversation_history"]) > max_history:
            self.data["conversation_history"] = self.data["conversation_history"][-max_history:]
        self.save()

    def get_history(self, limit: int = 20) -> list:
        """Return recent history formatted as OpenAI messages."""
        history = self.data["conversation_history"][-limit:]
        return [{"role": h["role"], "content": h["content"]} for h in history]

    def get_context_summary(self) -> str:
        """Build a context string for the system prompt."""
        user_info = {k: v for k, v in self.data.get("user", {}).items() if k != "last_updated"}
        facts = self.data.get("facts", {})

        parts = []
        if user_info:
            parts.append("User profile: " + ", ".join(f"{k}: {v}" for k, v in user_info.items()))
        if facts:
            parts.append("Stored memories: " + "; ".join(f"{k} = {v['value']}" for k, v in facts.items()))

        return "\n".join(parts) if parts else ""
