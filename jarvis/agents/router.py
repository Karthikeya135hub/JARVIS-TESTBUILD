"""
J.A.R.V.I.S. — Intent Router
Fast classification of user input → specialist agent category.
Uses gpt-4o-mini (cheap + fast) for routing to avoid latency.
"""

from openai import OpenAI
from config import OPENAI_API_KEY, OPENAI_MODEL, GROQ_API_KEY, GROQ_BASE_URL

_ROUTING_PROMPT = """\
Classify the user's request into exactly ONE category:
  system_control  — PC control: volume, brightness, Wi-Fi, Bluetooth, media, apps, power, screenshots
  research        — Web search, news, facts, questions about the world, current events
  productivity    — Writing, drafting, summarizing, code help, calculations, planning
  memory          — Remember/recall personal info, preferences, past facts
  messaging       — Send WhatsApp, send email, message someone
  notification    — Send a desktop notification, check system alerts
  conversation    — Casual chat, jokes, greetings, general questions, opinions
Respond with ONLY the category name. Nothing else."""


class AgentRouter:
    CATEGORIES = frozenset({
        "system_control", "research", "productivity",
        "memory", "messaging", "notification", "conversation",
    })

    def __init__(self):
        if GROQ_API_KEY:
            self._client = OpenAI(api_key=GROQ_API_KEY, base_url=GROQ_BASE_URL)
            self._model  = "llama-3.1-8b-instant"   # fastest Groq model for routing
        elif OPENAI_API_KEY:
            self._client = OpenAI(api_key=OPENAI_API_KEY)
            self._model  = "gpt-4o-mini"
        else:
            self._client = None
            self._model  = None

    def classify(self, user_input: str) -> str:
        """Return the most appropriate agent category for this input."""
        if not self._client or not self._model:
            return "conversation"
        try:
            resp = self._client.chat.completions.create(
                model=self._model,
                messages=[
                    {"role": "system", "content": _ROUTING_PROMPT},
                    {"role": "user",   "content": user_input},
                ],
                max_tokens=10,
                temperature=0,
            )
            cat = resp.choices[0].message.content.strip().lower()
            return cat if cat in self.CATEGORIES else "conversation"
        except Exception:
            return "conversation"
