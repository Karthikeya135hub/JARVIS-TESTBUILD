"""
J.A.R.V.I.S. — Web Search
Powered by DuckDuckGo (no API key required).
"""

from duckduckgo_search import DDGS


class WebSearch:

    @staticmethod
    def search(query: str, max_results: int = 5) -> str:
        """General web search."""
        try:
            results = list(DDGS().text(query, max_results=max_results))
            if not results:
                return "No results found for that query, sir."

            lines = []
            for i, r in enumerate(results, 1):
                title = r.get("title", "No title")
                body  = r.get("body", "")
                href  = r.get("href", "")
                lines.append(f"{i}. {title}\n   {body}\n   {href}")

            return "\n\n".join(lines)

        except Exception as e:
            return f"Web search encountered an error: {e}"

    @staticmethod
    def news(query: str, max_results: int = 5) -> str:
        """Search for recent news."""
        try:
            results = list(DDGS().news(query, max_results=max_results))
            if not results:
                return "No news found for that topic, sir."

            lines = []
            for i, r in enumerate(results, 1):
                title  = r.get("title", "No title")
                body   = r.get("body", "")
                source = r.get("source", "Unknown source")
                lines.append(f"{i}. {title}  [{source}]\n   {body}")

            return "\n\n".join(lines)

        except Exception as e:
            return f"News search encountered an error: {e}"
