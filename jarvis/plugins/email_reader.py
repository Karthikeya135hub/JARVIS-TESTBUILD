"""
J.A.R.V.I.S. — Email Reader
Read unread emails via IMAP. Supports Gmail, Outlook, Yahoo — any IMAP provider.
Uses only Python stdlib (imaplib + email) — no extra packages needed.

.env keys:
  EMAIL_ADDRESS       = you@gmail.com
  EMAIL_APP_PASSWORD  = xxxx xxxx xxxx xxxx   (Gmail App Password or account password)
  EMAIL_IMAP_SERVER   = imap.gmail.com         (optional — auto-detected from domain)

Gmail setup:
  1. Enable 2-Step Verification at myaccount.google.com
  2. Go to myaccount.google.com/apppasswords
  3. Create an App Password → copy the 16-character code
  4. Paste it as EMAIL_APP_PASSWORD in .env

Outlook setup:
  EMAIL_IMAP_SERVER=imap-mail.outlook.com
"""

import email
import imaplib
import os
from email.header import decode_header


# ── Helpers ───────────────────────────────────────────────────────────────────

def _decode_str(val) -> str:
    """Decode RFC 2047 encoded email header to plain string."""
    if val is None:
        return ""
    if isinstance(val, str):
        return val
    parts = decode_header(val)
    result = []
    for b, enc in parts:
        if isinstance(b, bytes):
            result.append(b.decode(enc or "utf-8", errors="replace"))
        else:
            result.append(b)
    return " ".join(result)


# ── IMAP auto-detection map ───────────────────────────────────────────────────

_IMAP_MAP: dict = {
    "gmail.com":      "imap.gmail.com",
    "googlemail.com": "imap.gmail.com",
    "outlook.com":    "imap-mail.outlook.com",
    "hotmail.com":    "imap-mail.outlook.com",
    "live.com":       "imap-mail.outlook.com",
    "yahoo.com":      "imap.mail.yahoo.com",
    "yahoo.co.uk":    "imap.mail.yahoo.com",
    "icloud.com":     "imap.mail.me.com",
    "me.com":         "imap.mail.me.com",
    "protonmail.com": "127.0.0.1",   # ProtonMail Bridge
    "pm.me":          "127.0.0.1",
}


class EmailReader:

    @staticmethod
    def _get_credentials():
        """Load email credentials from environment."""
        addr     = os.getenv("EMAIL_ADDRESS", "").strip()
        password = os.getenv("EMAIL_APP_PASSWORD", "").strip()
        server   = os.getenv("EMAIL_IMAP_SERVER", "").strip()
        if not addr or not password:
            return None, None, None
        if not server:
            domain = addr.split("@")[-1].lower()
            server = _IMAP_MAP.get(domain, f"imap.{domain}")
        return addr, password, server

    @staticmethod
    def _not_configured_msg() -> str:
        return (
            "Email is not configured, sir. Please add the following to your .env file:\n"
            "  EMAIL_ADDRESS=you@gmail.com\n"
            "  EMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx\n"
            "For Gmail, create an App Password at myaccount.google.com/apppasswords."
        )

    @staticmethod
    def read_emails(count: int = 5, folder: str = "INBOX") -> str:
        """Connect via IMAP and return unread email summaries."""
        addr, password, server = EmailReader._get_credentials()
        if not addr:
            return EmailReader._not_configured_msg()

        try:
            mail = imaplib.IMAP4_SSL(server, 993)
            mail.login(addr, password)
            mail.select(folder, readonly=True)

            status, data = mail.search(None, "UNSEEN")
            if status != "OK" or not data or not data[0]:
                mail.logout()
                return "No unread emails, sir. Your inbox is clear."

            ids       = list(reversed(data[0].split()))
            total     = len(ids)
            ids       = ids[:count]
            summaries = []

            for uid in ids:
                status, msg_data = mail.fetch(uid, "(RFC822)")
                if status != "OK" or not msg_data or not msg_data[0]:
                    continue
                raw = msg_data[0][1]
                msg = email.message_from_bytes(raw)

                subject  = _decode_str(msg.get("Subject", "(no subject)"))
                sender   = _decode_str(msg.get("From", "unknown"))
                date_str = _decode_str(msg.get("Date", ""))[:25]

                # Extract plain-text body
                body = ""
                if msg.is_multipart():
                    for part in msg.walk():
                        if part.get_content_type() == "text/plain":
                            payload = part.get_payload(decode=True)
                            if payload:
                                charset = part.get_content_charset() or "utf-8"
                                body = payload.decode(charset, errors="replace")
                                break
                else:
                    payload = msg.get_payload(decode=True)
                    if payload:
                        charset = msg.get_content_charset() or "utf-8"
                        body = payload.decode(charset, errors="replace")

                body = " ".join(body.split())[:200]
                summaries.append(
                    f"From    : {sender[:50]}\n"
                    f"Subject : {subject}\n"
                    f"Date    : {date_str}\n"
                    f"Preview : {body}"
                )

            mail.logout()

            if not summaries:
                return "No unread emails could be fetched, sir."

            header = (
                f"You have {total} unread email(s) in your inbox, sir. "
                f"Here are the latest {len(summaries)}:\n\n"
            )
            return header + "\n\n─────\n\n".join(summaries)

        except imaplib.IMAP4.error as e:
            return (
                f"Email login failed: {e}\n"
                "For Gmail, use an App Password (not your regular password). "
                "Enable at myaccount.google.com/apppasswords, sir."
            )
        except OSError as e:
            return f"Could not connect to email server '{server}': {e}"
        except Exception as e:
            return f"Email error: {e}"

    @staticmethod
    def get_unread_count() -> str:
        """Quick count of unread messages — fast, no full fetch."""
        addr, password, server = EmailReader._get_credentials()
        if not addr:
            return EmailReader._not_configured_msg()
        try:
            mail = imaplib.IMAP4_SSL(server, 993)
            mail.login(addr, password)
            mail.select("INBOX", readonly=True)
            status, data = mail.search(None, "UNSEEN")
            mail.logout()
            if status != "OK" or not data or not data[0]:
                return "No unread emails, sir. Your inbox is clear."
            count = len(data[0].split())
            return f"You have {count} unread email{'s' if count != 1 else ''} in your inbox, sir."
        except Exception as e:
            return f"Could not check email: {e}"
