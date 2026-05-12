"""
J.A.R.V.I.S. — Translator Plugin
Free translation using deep_translator (Google Translate backend).
No API key required.

Supports ~100 languages. Common shortcuts:
  en, fr, de, es, it, pt, zh-CN, zh-TW, ja, ko, ar, ru, hi, tr, nl, sv, pl
"""

# ── Language aliases for natural speech ──────────────────────────────────────

LANG_MAP: dict[str, str] = {
    "english":            "en",
    "french":             "fr",
    "spanish":            "es",
    "german":             "de",
    "italian":            "it",
    "portuguese":         "pt",
    "chinese":            "zh-CN",
    "chinese simplified": "zh-CN",
    "chinese traditional":"zh-TW",
    "mandarin":           "zh-CN",
    "japanese":           "ja",
    "korean":             "ko",
    "arabic":             "ar",
    "russian":            "ru",
    "hindi":              "hi",
    "turkish":            "tr",
    "dutch":              "nl",
    "swedish":            "sv",
    "polish":             "pl",
    "greek":              "el",
    "hebrew":             "he",
    "thai":               "th",
    "vietnamese":         "vi",
    "indonesian":         "id",
    "malay":              "ms",
    "bengali":            "bn",
    "urdu":               "ur",
    "tamil":              "ta",
    "telugu":             "te",
    "romanian":           "ro",
    "hungarian":          "hu",
    "czech":              "cs",
    "danish":             "da",
    "finnish":            "fi",
    "norwegian":          "no",
    "ukrainian":          "uk",
    "persian":            "fa",
    "farsi":              "fa",
    "swahili":            "sw",
    "afrikaans":          "af",
    "latin":              "la",
}


class Translator:

    @staticmethod
    def translate(text: str, target: str, source: str = "auto") -> str:
        """
        Translate `text` into `target` language.
        `target` can be a language name ("French") or code ("fr").
        `source` is "auto" by default (auto-detect).
        """
        if not text.strip():
            return "Nothing to translate, sir."

        try:
            from deep_translator import GoogleTranslator
        except ImportError:
            return (
                "The translation module needs deep_translator, sir. "
                "Run: pip install deep-translator"
            )

        # Resolve language names to codes
        tgt_code = LANG_MAP.get(target.lower().strip(), target.lower().strip())
        src_code = "auto" if source.lower() == "auto" else \
                   LANG_MAP.get(source.lower().strip(), source.lower().strip())

        try:
            result = GoogleTranslator(source=src_code, target=tgt_code).translate(text)
            # Get readable language name for output
            tgt_name = next(
                (name.title() for name, code in LANG_MAP.items() if code == tgt_code),
                tgt_code.upper()
            )
            return f"In {tgt_name}: {result}"
        except Exception as e:
            return f"Translation failed: {e}"

    @staticmethod
    def detect_language(text: str) -> str:
        """Detect the language of a piece of text."""
        try:
            from deep_translator import GoogleTranslator
            from langdetect import detect
            lang_code = detect(text)
            lang_name = next(
                (name.title() for name, code in LANG_MAP.items() if code == lang_code),
                lang_code
            )
            return f"That appears to be {lang_name}, sir."
        except ImportError:
            # fallback: just try translating and let Google detect
            return "Language detection requires langdetect, sir. Run: pip install langdetect"
        except Exception as e:
            return f"Language detection failed: {e}"
