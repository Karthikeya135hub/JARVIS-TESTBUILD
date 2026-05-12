"""
J.A.R.V.I.S. — Browser Automation Plugin  v1.0

"Open the first YouTube result for Metallica"
"Go to github.com"
"Search Amazon for mechanical keyboards"
"Fill in the form and click submit"
"Take a screenshot of that page"
"Scroll down / click the button / go back"
"Extract all text from this page"
"Find the price of X on Amazon"

Uses Playwright (async under the hood, sync wrapper for Jarvis).
Falls back to webbrowser + pyautogui for simple URL/search if Playwright unavailable.
"""

import os
import threading
import time
from typing import Optional

# ── Playwright detection ──────────────────────────────────────────────────────
try:
    from playwright.sync_api import sync_playwright, Browser, Page  # type: ignore
    _PW_OK = True
except ImportError:
    _PW_OK = False

_browser_lock = threading.Lock()
_pw_instance  = None   # persistent playwright context
_browser: Optional[object] = None
_page: Optional[object] = None


def _ensure_browser() -> tuple:
    """Return (playwright, browser, page) — reuse existing if open."""
    global _pw_instance, _browser, _page

    if not _PW_OK:
        raise RuntimeError(
            "Playwright not installed. Run:  pip install playwright && python -m playwright install chromium"
        )

    with _browser_lock:
        if _pw_instance is None:
            _pw_instance = sync_playwright().start()
            _browser = _pw_instance.chromium.launch(
                headless=False,          # visible — Tony sees the browser
                args=["--start-maximized"],
            )
            _page = _browser.new_page()
            _page.set_viewport_size({"width": 1280, "height": 800})

        elif _browser is None or not _browser.is_connected():
            _browser = _pw_instance.chromium.launch(
                headless=False,
                args=["--start-maximized"],
            )
            _page = _browser.new_page()

        elif _page is None or _page.is_closed():
            _page = _browser.new_page()

    return _pw_instance, _browser, _page


# ── Public API ────────────────────────────────────────────────────────────────

def open_url(url: str) -> str:
    """Navigate to a URL in the browser."""
    # Normalise URL
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    if _PW_OK:
        try:
            _, _, page = _ensure_browser()
            page.goto(url, wait_until="domcontentloaded", timeout=30_000)
            return f"Navigated to {url}, sir."
        except Exception as e:
            return f"Navigation error: {e}"
    else:
        import webbrowser
        webbrowser.open(url)
        return f"Opened {url} in your default browser, sir."


def web_search_browser(query: str, engine: str = "google") -> str:
    """Open a browser search for the given query."""
    engines = {
        "google":    f"https://www.google.com/search?q={_urlencode(query)}",
        "bing":      f"https://www.bing.com/search?q={_urlencode(query)}",
        "duckduckgo":f"https://duckduckgo.com/?q={_urlencode(query)}",
        "youtube":   f"https://www.youtube.com/results?search_query={_urlencode(query)}",
        "amazon":    f"https://www.amazon.co.uk/s?k={_urlencode(query)}",
        "reddit":    f"https://www.reddit.com/search/?q={_urlencode(query)}",
        "github":    f"https://github.com/search?q={_urlencode(query)}",
    }
    url = engines.get(engine.lower(), engines["google"])
    return open_url(url)


def click_element(selector: str) -> str:
    """Click a CSS selector or text on the current page."""
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        # Try CSS selector first, then text
        try:
            page.click(selector, timeout=5_000)
        except Exception:
            page.click(f"text={selector}", timeout=5_000)
        return f"Clicked '{selector}', sir."
    except Exception as e:
        return f"Could not click '{selector}': {e}"


def type_in_field(selector: str, text: str) -> str:
    """Type text into a form field (CSS selector or placeholder text)."""
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        try:
            page.fill(selector, text)
        except Exception:
            page.fill(f"[placeholder*='{selector}']", text)
        return f"Typed into '{selector}', sir."
    except Exception as e:
        return f"Could not type into '{selector}': {e}"


def scroll_page(direction: str = "down", amount: int = 3) -> str:
    """Scroll the current page up or down."""
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        px = amount * 300
        if direction.lower() == "up":
            px = -px
        page.evaluate(f"window.scrollBy(0, {px})")
        return f"Scrolled {direction}, sir."
    except Exception as e:
        return f"Scroll error: {e}"


def go_back() -> str:
    """Navigate back in browser history."""
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        page.go_back(wait_until="domcontentloaded", timeout=10_000)
        return "Gone back, sir."
    except Exception as e:
        return f"Could not go back: {e}"


def go_forward() -> str:
    """Navigate forward in browser history."""
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        page.go_forward(wait_until="domcontentloaded", timeout=10_000)
        return "Gone forward, sir."
    except Exception as e:
        return f"Could not go forward: {e}"


def get_page_text() -> str:
    """Extract all visible text from the current page (great for reading articles)."""
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        text = page.inner_text("body")
        # Trim to a readable length
        if len(text) > 4000:
            text = text[:4000] + "\n\n[...content truncated — ask me for more]"
        return text.strip()
    except Exception as e:
        return f"Could not extract page text: {e}"


def get_page_title() -> str:
    """Return the title of the current page."""
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        return page.title() or "No title found."
    except Exception as e:
        return f"Error: {e}"


def get_current_url() -> str:
    """Return the URL of the current page."""
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        return page.url
    except Exception as e:
        return f"Error: {e}"


def screenshot_page(save_path: Optional[str] = None) -> str:
    """Take a full-page screenshot and save it to the Desktop."""
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        if not save_path:
            desktop = os.path.join(os.path.expanduser("~"), "Desktop")
            os.makedirs(desktop, exist_ok=True)
            from datetime import datetime
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_path = os.path.join(desktop, f"browser_screenshot_{ts}.png")
        page.screenshot(path=save_path, full_page=True)
        return f"Page screenshot saved to {save_path}, sir."
    except Exception as e:
        return f"Screenshot error: {e}"


def find_on_page(query: str) -> str:
    """
    Find text, prices, or information on the current page.
    Returns a brief excerpt of the relevant section.
    """
    if not _PW_OK:
        return "Browser automation requires Playwright, sir."
    try:
        _, _, page = _ensure_browser()
        # Highlight matching text
        results = page.locator(f"text={query}").all_text_contents()
        if results:
            return " | ".join(results[:5])
        # Fallback: search in full text
        body = page.inner_text("body")
        lower_body = body.lower()
        idx = lower_body.find(query.lower())
        if idx >= 0:
            snippet = body[max(0, idx - 100): idx + 300].strip()
            return snippet
        return f"Could not find '{query}' on this page, sir."
    except Exception as e:
        return f"Search error: {e}"


def close_browser() -> str:
    """Close the browser."""
    global _pw_instance, _browser, _page
    try:
        if _browser:
            _browser.close()
            _browser = None
            _page = None
        if _pw_instance:
            _pw_instance.stop()
            _pw_instance = None
        return "Browser closed, sir."
    except Exception as e:
        return f"Error closing browser: {e}"


# ── Helpers ───────────────────────────────────────────────────────────────────

def _urlencode(text: str) -> str:
    from urllib.parse import quote_plus
    return quote_plus(text)
