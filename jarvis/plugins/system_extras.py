"""
J.A.R.V.I.S. — System Extras
Collection of daily-use utilities. All stdlib or single lightweight package.

  Password generator  : cryptographically secure, copies to clipboard
  QR code             : saves PNG to Desktop   (requires: qrcode[pil])
  Countdown to date   : "how many days till Christmas?"
  Text hasher         : MD5 / SHA256 / SHA512
  Base64              : encode + decode
  UUID generator      : copies to clipboard
  Word definition     : free Dictionary API (no key)
  World time          : any city or timezone (WorldTimeAPI + fallback map)
  Randomiser          : dice roll, coin flip, random number
  Text transform      : upper / lower / title / camel / snake / kebab / reverse
  App uptime          : "how long has Chrome been running?"
  Startup programs    : what launches with Windows
  Wikipedia summary   : brief article intro for any topic
"""

import base64
import hashlib
import os
import random
import re
import secrets
import string
import subprocess
import uuid
from datetime import datetime
from typing import Optional

import requests

_TIMEOUT = 8


# ── Clipboard helper ──────────────────────────────────────────────────────────

def _copy_to_clipboard(text: str) -> bool:
    try:
        import pyperclip
        pyperclip.copy(text)
        return True
    except ImportError:
        pass
    try:
        safe = text.replace("'", "\\'")
        subprocess.run(
            ["powershell", "-NoProfile", "-Command", f"Set-Clipboard -Value '{safe}'"],
            capture_output=True, timeout=5,
        )
        return True
    except Exception:
        return False


# ── City → UTC offset map (fallback when WorldTimeAPI unavailable) ────────────
_CITY_TZ: dict = {
    "london":       "Europe/London",       "uk": "Europe/London",
    "paris":        "Europe/Paris",        "france": "Europe/Paris",
    "berlin":       "Europe/Berlin",       "germany": "Europe/Berlin",
    "rome":         "Europe/Rome",         "italy": "Europe/Rome",
    "madrid":       "Europe/Madrid",       "spain": "Europe/Madrid",
    "amsterdam":    "Europe/Amsterdam",
    "moscow":       "Europe/Moscow",       "russia": "Europe/Moscow",
    "istanbul":     "Europe/Istanbul",     "turkey": "Europe/Istanbul",
    "dubai":        "Asia/Dubai",          "uae": "Asia/Dubai",
    "mumbai":       "Asia/Kolkata",        "delhi": "Asia/Kolkata",
    "india":        "Asia/Kolkata",        "kolkata": "Asia/Kolkata",
    "bangalore":    "Asia/Kolkata",        "hyderabad": "Asia/Kolkata",
    "karachi":      "Asia/Karachi",        "pakistan": "Asia/Karachi",
    "beijing":      "Asia/Shanghai",       "shanghai": "Asia/Shanghai",
    "china":        "Asia/Shanghai",
    "tokyo":        "Asia/Tokyo",          "japan": "Asia/Tokyo",
    "seoul":        "Asia/Seoul",          "korea": "Asia/Seoul",
    "singapore":    "Asia/Singapore",
    "hong kong":    "Asia/Hong_Kong",
    "bangkok":      "Asia/Bangkok",        "thailand": "Asia/Bangkok",
    "jakarta":      "Asia/Jakarta",        "indonesia": "Asia/Jakarta",
    "riyadh":       "Asia/Riyadh",         "saudi": "Asia/Riyadh",
    "tehran":       "Asia/Tehran",         "iran": "Asia/Tehran",
    "cairo":        "Africa/Cairo",        "egypt": "Africa/Cairo",
    "nairobi":      "Africa/Nairobi",      "kenya": "Africa/Nairobi",
    "johannesburg": "Africa/Johannesburg", "south africa": "Africa/Johannesburg",
    "sydney":       "Australia/Sydney",    "melbourne": "Australia/Melbourne",
    "australia":    "Australia/Sydney",
    "new york":     "America/New_York",    "nyc": "America/New_York",
    "new york city": "America/New_York",
    "los angeles":  "America/Los_Angeles", "la": "America/Los_Angeles",
    "chicago":      "America/Chicago",
    "toronto":      "America/Toronto",     "canada": "America/Toronto",
    "sao paulo":    "America/Sao_Paulo",   "brazil": "America/Sao_Paulo",
    "mexico city":  "America/Mexico_City",
}


class SystemExtras:

    # ── Password generator ────────────────────────────────────────────────────

    @staticmethod
    def generate_password(length: int = 16, include_symbols: bool = True) -> str:
        length = max(8, min(128, length))
        chars  = string.ascii_letters + string.digits
        syms   = "!@#$%^&*()-_=+"
        if include_symbols:
            chars += syms

        pwd = [
            secrets.choice(string.ascii_uppercase),
            secrets.choice(string.ascii_lowercase),
            secrets.choice(string.digits),
        ]
        if include_symbols:
            pwd.append(secrets.choice(syms))
        while len(pwd) < length:
            pwd.append(secrets.choice(chars))

        # Shuffle with cryptographic randomness
        for i in range(len(pwd) - 1, 0, -1):
            j = secrets.randbelow(i + 1)
            pwd[i], pwd[j] = pwd[j], pwd[i]

        password = "".join(pwd)
        copied   = _copy_to_clipboard(password)
        clip_msg = " Copied to clipboard." if copied else ""
        return f"Generated password ({length} chars): {password}{clip_msg}"

    # ── QR code ───────────────────────────────────────────────────────────────

    @staticmethod
    def generate_qr_code(content: str) -> str:
        try:
            import qrcode
            desktop  = os.path.join(os.path.expanduser("~"), "Desktop")
            os.makedirs(desktop, exist_ok=True)
            filename = f"qr_{datetime.now().strftime('%H%M%S')}.png"
            path     = os.path.join(desktop, filename)

            qr = qrcode.QRCode(version=1, box_size=10, border=4)
            qr.add_data(content)
            qr.make(fit=True)
            qr.make_image(fill_color="black", back_color="white").save(path)
            subprocess.Popen(["explorer", path])
            return f"QR code saved to Desktop as '{filename}' and opened, sir."
        except ImportError:
            return "QR code requires qrcode. Run: pip install 'qrcode[pil]'"
        except Exception as e:
            return f"QR code error: {e}"

    # ── Countdown ─────────────────────────────────────────────────────────────

    @staticmethod
    def countdown_to_date(date_str: str) -> str:
        ds = date_str.strip()
        target: Optional[datetime] = None

        # Natural-language specials
        now   = datetime.now()
        lower = ds.lower()
        _specials = {
            "christmas":       (12, 25),
            "new year":        (1,  1),
            "halloween":       (10, 31),
            "valentine":       (2,  14),
            "valentine's day": (2,  14),
        }
        for keyword, (mo, day) in _specials.items():
            if keyword in lower:
                t = datetime(now.year, mo, day)
                if mo == 1:
                    t = datetime(now.year + 1, mo, day)
                elif t.date() <= now.date():
                    t = t.replace(year=now.year + 1)
                target = t
                break

        if target is None:
            for fmt in ("%d/%m/%Y", "%m/%d/%Y", "%Y-%m-%d",
                        "%d %B %Y", "%B %d %Y", "%d %b %Y",
                        "%B %d", "%d %B", "%b %d"):
                try:
                    t = datetime.strptime(ds, fmt)
                    if t.year == 1900:
                        t = t.replace(year=now.year)
                        if t.date() < now.date():
                            t = t.replace(year=now.year + 1)
                    target = t
                    break
                except ValueError:
                    continue

        if target is None:
            return f"Could not parse '{ds}'. Try '25 December' or '2026-06-01', sir."

        diff = target - now
        if diff.total_seconds() < 0:
            diff   = now - target
            days   = diff.days
            hours  = diff.seconds // 3600
            return f"'{date_str}' was {days} day{'s' if days != 1 else ''} and {hours} hours ago, sir."

        days  = diff.days
        hours = diff.seconds // 3600
        mins  = (diff.seconds % 3600) // 60

        if days == 0:
            return f"'{date_str}' is today, sir — only {hours}h {mins}m remaining!"
        if days == 1:
            return f"'{date_str}' is tomorrow, sir — {hours} hours from now."
        months = days // 30
        weeks  = days // 7
        rem    = days % 7
        if days > 60:
            return f"'{date_str}' is in {months} months ({days} days total), sir."
        return f"'{date_str}' is in {days} days ({weeks} weeks and {rem} days), sir."

    # ── Hash ─────────────────────────────────────────────────────────────────

    @staticmethod
    def hash_text(text: str, algorithm: str = "sha256") -> str:
        algo = algorithm.lower().replace("-", "").replace("_", "")
        algos = {
            "md5":     hashlib.md5,
            "sha1":    hashlib.sha1,
            "sha256":  hashlib.sha256,
            "sha512":  hashlib.sha512,
            "sha3256": hashlib.sha3_256,
        }
        fn = algos.get(algo)
        if not fn:
            return f"Unknown algorithm '{algorithm}'. Options: MD5, SHA1, SHA256, SHA512, sir."
        h = fn(text.encode("utf-8")).hexdigest()
        _copy_to_clipboard(h)
        return f"{algorithm.upper()} hash (copied to clipboard):\n{h}"

    # ── Base64 ────────────────────────────────────────────────────────────────

    @staticmethod
    def encode_base64(text: str) -> str:
        result = base64.b64encode(text.encode("utf-8")).decode("ascii")
        _copy_to_clipboard(result)
        return f"Base64 encoded (copied to clipboard):\n{result}"

    @staticmethod
    def decode_base64(text: str) -> str:
        try:
            decoded = base64.b64decode(text.strip().encode("ascii")).decode("utf-8")
            return f"Base64 decoded:\n{decoded}"
        except Exception as e:
            return f"Base64 decode failed: {e}"

    # ── UUID ─────────────────────────────────────────────────────────────────

    @staticmethod
    def generate_uuid() -> str:
        u = str(uuid.uuid4())
        _copy_to_clipboard(u)
        return f"UUID generated (copied to clipboard): {u}"

    # ── Dictionary ────────────────────────────────────────────────────────────

    @staticmethod
    def word_definition(word: str) -> str:
        """Look up a word using the free dictionaryapi.dev."""
        word = word.strip().lower()
        url  = f"https://api.dictionaryapi.dev/api/v2/entries/en/{word}"
        try:
            r = requests.get(url, timeout=_TIMEOUT)
            if r.status_code == 404:
                return f"No definition found for '{word}', sir."
            r.raise_for_status()
            entry    = r.json()[0]
            phonetic = entry.get("phonetic", "")
            meanings = entry.get("meanings", [])

            lines = [f"Definition of '{word}'"]
            if phonetic:
                lines.append(f"Phonetic: {phonetic}")

            for meaning in meanings[:2]:
                pos  = meaning.get("partOfSpeech", "")
                defs = meaning.get("definitions", [])
                if pos:
                    lines.append(f"\n{pos.capitalize()}:")
                for d in defs[:2]:
                    defn = d.get("definition", "")
                    ex   = d.get("example", "")
                    lines.append(f"  • {defn}")
                    if ex:
                        lines.append(f"    e.g. \"{ex}\"")

            return "\n".join(lines)
        except Exception as e:
            return f"Dictionary lookup failed: {e}"

    # ── World time ────────────────────────────────────────────────────────────

    @staticmethod
    def world_time(city: str) -> str:
        """Current time in any city. Uses WorldTimeAPI with city map fallback."""
        tz = _CITY_TZ.get(city.lower().strip())
        if not tz:
            # Direct match by city fragment in known TZ strings
            city_slug = city.lower().replace(" ", "_")
            # Try WorldTimeAPI timezone list
            try:
                r = requests.get("https://worldtimeapi.org/api/timezone/", timeout=5)
                zones = r.json()
                matches = [z for z in zones if city_slug in z.lower()]
                tz = matches[0] if matches else None
            except Exception:
                pass

        if not tz:
            return (
                f"Could not find timezone for '{city}', sir. "
                "Try a major city name like 'Tokyo', 'Dubai', or 'New York'."
            )

        try:
            r    = requests.get(f"https://worldtimeapi.org/api/timezone/{tz}", timeout=6)
            r.raise_for_status()
            info = r.json()
            raw  = info.get("datetime", "")[:19]
            abbr = info.get("abbreviation", "")
            utc  = info.get("utc_offset", "")
            dt   = datetime.fromisoformat(raw)
            return (
                f"It is {dt.strftime('%I:%M %p')} on {dt.strftime('%A, %B %d')} "
                f"in {city} ({abbr}, UTC{utc}), sir."
            )
        except Exception as e:
            return f"World time lookup failed: {e}"

    # ── Randomiser ────────────────────────────────────────────────────────────

    @staticmethod
    def random_number(min_val: int = 1, max_val: int = 100) -> str:
        n = random.randint(min_val, max_val)
        return f"Random number between {min_val} and {max_val}: {n}, sir."

    @staticmethod
    def flip_coin() -> str:
        return f"The coin landed on {random.choice(['Heads', 'Tails'])}, sir."

    @staticmethod
    def roll_dice(sides: int = 6, count: int = 1) -> str:
        sides = max(2, min(1000, sides))
        count = max(1, min(20,   count))
        rolls = [random.randint(1, sides) for _ in range(count)]
        if count == 1:
            return f"Rolled a d{sides}: {rolls[0]}, sir."
        return f"Rolled {count}d{sides}: {rolls} — total: {sum(rolls)}, sir."

    # ── Text transform ────────────────────────────────────────────────────────

    @staticmethod
    def text_transform(text: str, style: str) -> str:
        s = style.lower().strip()
        transforms = {
            ("upper", "uppercase", "caps", "all caps"):              lambda t: t.upper(),
            ("lower", "lowercase"):                                   lambda t: t.lower(),
            ("title", "title case"):                                  lambda t: t.title(),
            ("sentence", "sentence case"):                            lambda t: t.capitalize(),
            ("reverse", "reversed", "backwards"):                     lambda t: t[::-1],
            ("camel", "camelcase", "camel case"):                     lambda t: (
                lambda w: w[0].lower() + "".join(x.capitalize() for x in w[1:])
            )(re.split(r"[\s_\-]+", t)),
            ("snake", "snake_case"):                                  lambda t: re.sub(r"[\s\-]+", "_", t).lower(),
            ("kebab", "kebab-case", "hyphen", "hyphen-case"):        lambda t: re.sub(r"[\s_]+", "-", t).lower(),
        }
        for keys, fn in transforms.items():
            if s in keys:
                try:
                    result = fn(text)
                    return result if isinstance(result, str) else "".join(result)
                except Exception as e:
                    return f"Transform failed: {e}"

        return (
            f"Unknown style '{style}', sir. "
            "Options: upper, lower, title, sentence, camel, snake, kebab, reverse."
        )

    # ── App uptime ────────────────────────────────────────────────────────────

    @staticmethod
    def app_uptime(app_name: str) -> str:
        """How long has a given process been running?"""
        try:
            import psutil
            key   = app_name.lower().replace(".exe", "").strip()
            found = []
            for proc in psutil.process_iter(["name", "create_time", "pid"]):
                name = proc.info["name"].lower().replace(".exe", "")
                if key in name:
                    ct  = datetime.fromtimestamp(proc.info["create_time"])
                    dur = datetime.now() - ct
                    h, rem = divmod(int(dur.total_seconds()), 3600)
                    m, s   = divmod(rem, 60)
                    found.append(
                        f"{proc.info['name']} (PID {proc.info['pid']}): "
                        f"running for {h}h {m}m {s}s (started {ct.strftime('%H:%M:%S')})"
                    )
            if not found:
                return f"No running process matching '{app_name}' found, sir."
            return "\n".join(found[:5])
        except Exception as e:
            return f"App uptime check failed: {e}"

    # ── Startup programs ─────────────────────────────────────────────────────

    @staticmethod
    def startup_programs() -> str:
        """List programs that launch with Windows startup."""
        ps = r"""
$paths = @(
    "HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run",
    "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Run"
)
$results = @()
foreach ($path in $paths) {
    if (Test-Path $path) {
        $props = Get-ItemProperty $path
        $props.PSObject.Properties |
            Where-Object { $_.MemberType -eq 'NoteProperty' -and $_.Name -notlike 'PS*' } |
            ForEach-Object { $results += $_.Name }
    }
}
$results | Sort-Object | Get-Unique
"""
        try:
            result = subprocess.run(
                ["powershell", "-NoProfile", "-Command", ps],
                capture_output=True, text=True, timeout=15,
            )
            names = [l.strip() for l in result.stdout.splitlines() if l.strip()]
            if not names:
                return "No startup programs found in registry, sir."
            return (
                f"{len(names)} startup program(s):\n"
                + "\n".join(f"  • {n}" for n in names[:20])
            )
        except Exception as e:
            return f"Startup programs check failed: {e}"

    # ── Wikipedia summary ─────────────────────────────────────────────────────

    @staticmethod
    def wikipedia_summary(query: str) -> str:
        """Fetch a 3–4 sentence intro from Wikipedia for any topic."""
        import urllib.parse
        base = "https://en.wikipedia.org/w/api.php"
        params = {
            "action":      "query",
            "prop":        "extracts",
            "exintro":     True,
            "explaintext": True,
            "redirects":   1,
            "titles":      query,
            "format":      "json",
            "exsentences": 4,
        }
        try:
            r = requests.get(base, params=params, timeout=_TIMEOUT,
                             headers={"User-Agent": "Jarvis/3.0"})
            r.raise_for_status()
            pages = r.json()["query"]["pages"]
            page  = next(iter(pages.values()))

            if "missing" in page:
                # Try search first
                sr_params = {
                    "action": "opensearch",
                    "search": query,
                    "limit":  1,
                    "format": "json",
                }
                rs = requests.get(base, params=sr_params, timeout=_TIMEOUT,
                                  headers={"User-Agent": "Jarvis/3.0"})
                found = rs.json()
                if found[1]:
                    return SystemExtras.wikipedia_summary(found[1][0])
                return f"No Wikipedia article found for '{query}', sir."

            title   = page.get("title", query)
            extract = (page.get("extract") or "").strip()
            if not extract:
                return f"Wikipedia has an article on '{title}' but no text preview, sir."

            sentences = re.split(r"(?<=[.!?])\s+", extract)[:4]
            return f"{title}: {' '.join(sentences)}"
        except Exception as e:
            return f"Wikipedia lookup failed: {e}"
