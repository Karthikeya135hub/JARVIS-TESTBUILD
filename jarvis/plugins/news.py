"""
J.A.R.V.I.S. — News Intelligence Module
Fetches categorised top headlines from public RSS feeds.
No API key required — all free.

Supported categories:
  top · world · finance · technology · politics · military
  markets · science · health · sports
"""

import time
from typing import Optional

# ── RSS Feed Registry ─────────────────────────────────────────────────────────

RSS_FEEDS: dict[str, list[tuple[str, str]]] = {
    "top": [
        ("BBC",      "https://feeds.bbci.co.uk/news/rss.xml"),
        ("Reuters",  "https://feeds.reuters.com/reuters/topNews"),
        ("AP News",  "https://apnews.com/apf-topnews"),
        ("NPR",      "https://feeds.npr.org/1001/rss.xml"),
    ],
    "world": [
        ("BBC World",   "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("Reuters",     "https://feeds.reuters.com/Reuters/worldNews"),
        ("Al Jazeera",  "https://www.aljazeera.com/xml/rss/all.xml"),
        ("DW News",     "https://rss.dw.com/xml/rss-en-all"),
    ],
    "finance": [
        ("Reuters Biz",  "https://feeds.reuters.com/reuters/businessNews"),
        ("CNBC",         "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=10000664"),
        ("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml"),
        ("Yahoo Finance","https://finance.yahoo.com/news/rssindex"),
    ],
    "technology": [
        ("TechCrunch", "https://techcrunch.com/feed/"),
        ("The Verge",  "https://www.theverge.com/rss/index.xml"),
        ("Ars Technica","https://feeds.arstechnica.com/arstechnica/index"),
        ("Wired",      "https://www.wired.com/feed/rss"),
    ],
    "politics": [
        ("Reuters Politics", "https://feeds.reuters.com/Reuters/PoliticsNews"),
        ("BBC Politics",     "https://feeds.bbci.co.uk/news/politics/rss.xml"),
        ("The Hill",         "https://thehill.com/news/feed/"),
    ],
    "military": [
        ("Defense News",   "https://www.defensenews.com/arc/outboundfeeds/rss/"),
        ("Breaking Defense","https://breakingdefense.com/feed/"),
        ("BBC World",       "https://feeds.bbci.co.uk/news/world/rss.xml"),
    ],
    "markets": [
        ("Reuters Markets",  "https://feeds.reuters.com/reuters/businessNews"),
        ("CNBC Markets",     "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=15839135"),
        ("Yahoo Finance",    "https://finance.yahoo.com/news/rssindex"),
        ("BBC Business",     "https://feeds.bbci.co.uk/news/business/rss.xml"),
    ],
    "science": [
        ("Science Daily",  "https://www.sciencedaily.com/rss/all.xml"),
        ("New Scientist",  "https://www.newscientist.com/feed/home"),
        ("BBC Science",    "https://feeds.bbci.co.uk/news/science_and_environment/rss.xml"),
    ],
    "health": [
        ("BBC Health",    "https://feeds.bbci.co.uk/news/health/rss.xml"),
        ("Reuters Health","https://feeds.reuters.com/reuters/healthNews"),
        ("WHO News",      "https://www.who.int/rss-feeds/news-english.xml"),
    ],
    "sports": [
        ("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml"),
        ("ESPN",      "https://www.espn.com/espn/rss/news"),
    ],
    "wars": [        # alias resolved below
        ("Reuters",      "https://feeds.reuters.com/Reuters/worldNews"),
        ("Al Jazeera",   "https://www.aljazeera.com/xml/rss/all.xml"),
        ("Defense News", "https://www.defensenews.com/arc/outboundfeeds/rss/"),
    ],
    "crypto": [
        ("CoinDesk",     "https://www.coindesk.com/arc/outboundfeeds/rss/"),
        ("Cointelegraph","https://cointelegraph.com/rss"),
        ("Yahoo Finance","https://finance.yahoo.com/news/rssindex"),
    ],
}

# ── Aliases mapping user-friendly names → feed categories ────────────────────

ALIASES: dict[str, str] = {
    "general":       "top",
    "global":        "world",
    "international": "world",
    "business":      "finance",
    "economy":       "finance",
    "economics":     "finance",
    "trading":       "markets",
    "stocks":        "markets",
    "stock market":  "markets",
    "defense":       "military",
    "war":           "wars",
    "conflict":      "wars",
    "tech":          "technology",
    "gaming":        "technology",
    "ai":            "technology",
    "latest":        "top",
    "news":          "top",
    "everything":    "top",
}

# ── Cache ─────────────────────────────────────────────────────────────────────

_CACHE: dict[str, tuple[float, list[dict]]] = {}
_CACHE_TTL = 300  # 5 minutes


class NewsPlugin:

    @staticmethod
    def get_news(category: str = "top", count: int = 10) -> str:
        """
        Fetch the top N headlines for the given category.
        Returns a formatted string ready to be spoken by Jarvis.
        """
        try:
            import feedparser  # noqa — checked gracefully
        except ImportError:
            return (
                "The news module requires feedparser, sir. "
                "Run: pip install feedparser"
            )

        cat = category.lower().strip()
        cat = ALIASES.get(cat, cat)
        if cat not in RSS_FEEDS:
            cat = "top"

        count = max(1, min(count, 20))

        # Check cache
        now = time.time()
        if cat in _CACHE and (now - _CACHE[cat][0]) < _CACHE_TTL:
            articles = _CACHE[cat][1]
        else:
            articles = NewsPlugin._fetch(cat)
            _CACHE[cat] = (now, articles)

        if not articles:
            return (
                f"I'm unable to retrieve {category} news at the moment, sir. "
                f"Please check your internet connection."
            )

        n       = min(count, len(articles))
        label   = category.title() if category != "top" else "Top"
        lines   = [f"Here are the top {n} {label} headlines, sir:"]
        for i, a in enumerate(articles[:n], 1):
            lines.append(f"{i}. [{a['source']}] {a['title']}")

        return "\n".join(lines)

    # ── Internal ──────────────────────────────────────────────────────────────

    @staticmethod
    def _fetch(cat: str) -> list[dict]:
        import feedparser

        articles: list[dict] = []
        feeds = RSS_FEEDS.get(cat, RSS_FEEDS["top"])

        for source, url in feeds:
            try:
                d = feedparser.parse(url)
                for entry in d.entries[:6]:
                    title = (entry.get("title") or "").strip()
                    if title and len(title) > 10:
                        articles.append({"source": source, "title": title})
            except Exception:
                continue

        # Deduplicate
        seen:    set[str]   = set()
        unique:  list[dict] = []
        for a in articles:
            if a["title"] not in seen:
                seen.add(a["title"])
                unique.append(a)

        return unique
