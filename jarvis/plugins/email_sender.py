"""
J.A.R.V.I.S. — Email Sender  v1.0

"JARVIS, send an email to John about the meeting tomorrow"
"Reply to the last email from Alice"
"Send Sarah the report — subject: Q2 results"
"Email my boss that I'll be late"

Uses Python stdlib smtplib + email — no extra packages.
Auto-detects SMTP server from email domain (Gmail, Outlook, Yahoo, iCloud).

.env keys (same as email_reader):
  EMAIL_ADDRESS       = you@gmail.com
  EMAIL_APP_PASSWORD  = xxxx xxxx xxxx xxxx
  EMAIL_SMTP_SERVER   = smtp.gmail.com   (optional — auto-detected)
  EMAIL_SMTP_PORT     = 587              (optional — default 587 TLS)

Gmail:  smtp.gmail.com:587
Outlook: smtp-mail.outlook.com:587
Yahoo:  smtp.mail.yahoo.com:587
iCloud: smtp.mail.me.com:587
"""

import os
import smtplib
import ssl
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Optional


# ── Config ────────────────────────────────────────────────────────────────────

_EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS", "")
_APP_PASSWORD  = os.getenv("EMAIL_APP_PASSWORD", "")
_SMTP_SERVER   = os.getenv("EMAIL_SMTP_SERVER", "")
_SMTP_PORT     = int(os.getenv("EMAIL_SMTP_PORT", "587"))

# Auto-detect SMTP server from email domain
_SMTP_MAP = {
    "gmail.com":      "smtp.gmail.com",
    "googlemail.com": "smtp.gmail.com",
    "outlook.com":    "smtp-mail.outlook.com",
    "hotmail.com":    "smtp-mail.outlook.com",
    "live.com":       "smtp-mail.outlook.com",
    "yahoo.com":      "smtp.mail.yahoo.com",
    "yahoo.co.uk":    "smtp.mail.yahoo.co.uk",
    "icloud.com":     "smtp.mail.me.com",
    "me.com":         "smtp.mail.me.com",
    "protonmail.com": "smtp.protonmail.com",
    "proton.me":      "smtp.protonmail.com",
    "zoho.com":       "smtp.zoho.com",
}


def _get_smtp_server() -> str:
    if _SMTP_SERVER:
        return _SMTP_SERVER
    if _EMAIL_ADDRESS and "@" in _EMAIL_ADDRESS:
        domain = _EMAIL_ADDRESS.split("@")[-1].lower()
        return _SMTP_MAP.get(domain, f"smtp.{domain}")
    return ""


# ── Internal ──────────────────────────────────────────────────────────────────

def _check_config() -> Optional[str]:
    """Return error string if not configured, None if OK."""
    if not _EMAIL_ADDRESS:
        return "EMAIL_ADDRESS not set in .env, sir."
    if not _APP_PASSWORD:
        return "EMAIL_APP_PASSWORD not set in .env, sir."
    if not _get_smtp_server():
        return "Could not determine SMTP server. Set EMAIL_SMTP_SERVER in .env, sir."
    return None


def _build_message(
    to: str,
    subject: str,
    body: str,
    reply_to_message_id: Optional[str] = None,
    reply_to_subject: Optional[str] = None,
) -> MIMEMultipart:
    """Build a MIME email message."""
    msg = MIMEMultipart("alternative")
    msg["From"]    = _EMAIL_ADDRESS
    msg["To"]      = to
    msg["Subject"] = subject

    # Threading headers for replies
    if reply_to_message_id:
        msg["In-Reply-To"] = reply_to_message_id
        msg["References"]  = reply_to_message_id

    # Plain text + HTML versions
    msg.attach(MIMEText(body, "plain", "utf-8"))
    html_body = body.replace("\n", "<br>")
    msg.attach(MIMEText(f"<html><body>{html_body}</body></html>", "html", "utf-8"))

    return msg


def _send_message(msg: MIMEMultipart) -> str:
    """Connect to SMTP and send the message."""
    server = _get_smtp_server()
    ctx    = ssl.create_default_context()

    try:
        with smtplib.SMTP(server, _SMTP_PORT, timeout=15) as smtp:
            smtp.ehlo()
            smtp.starttls(context=ctx)
            smtp.login(_EMAIL_ADDRESS, _APP_PASSWORD)
            smtp.sendmail(_EMAIL_ADDRESS, msg["To"], msg.as_string())
        return "sent"
    except smtplib.SMTPAuthenticationError:
        return "auth_error"
    except smtplib.SMTPRecipientsRefused:
        return "bad_recipient"
    except Exception as e:
        return f"error: {e}"


# ── Public API ────────────────────────────────────────────────────────────────

def send_email(to: str, subject: str, body: str) -> str:
    """
    Compose and send an email.

    Args:
        to:      Recipient email address.
        subject: Email subject line.
        body:    Plain text email body.

    Returns:
        Confirmation or error string.
    """
    err = _check_config()
    if err:
        return err

    msg    = _build_message(to, subject, body)
    result = _send_message(msg)

    if result == "sent":
        return f"Email sent to {to} with subject '{subject}', sir."
    elif result == "auth_error":
        return (
            "Authentication failed, sir. Please verify EMAIL_APP_PASSWORD in your .env. "
            "For Gmail, use an App Password from myaccount.google.com/apppasswords."
        )
    elif result == "bad_recipient":
        return f"The address '{to}' was rejected by the server, sir. Please double-check it."
    else:
        return f"Could not send email, sir: {result}"


def reply_to_email(original_sender: str, original_subject: str,
                   body: str, message_id: Optional[str] = None) -> str:
    """
    Reply to an email.

    Args:
        original_sender:  The original sender's email address (reply goes to them).
        original_subject: The original email subject (Re: is prepended automatically).
        body:             Your reply text.
        message_id:       Original message-id for threading (optional).

    Returns:
        Confirmation or error string.
    """
    err = _check_config()
    if err:
        return err

    subject = original_subject if original_subject.lower().startswith("re:") \
              else f"Re: {original_subject}"

    msg    = _build_message(original_sender, subject, body, message_id, original_subject)
    result = _send_message(msg)

    if result == "sent":
        return f"Reply sent to {original_sender}, sir."
    elif result == "auth_error":
        return "Authentication failed, sir. Check EMAIL_APP_PASSWORD in .env."
    else:
        return f"Could not send reply, sir: {result}"


def draft_email(to: str, subject: str, body: str) -> str:
    """
    Preview an email without sending it — useful for JARVIS to confirm before sending.
    Returns a formatted preview string.
    """
    return (
        f"Draft ready for review, sir:\n"
        f"  To      : {to}\n"
        f"  Subject : {subject}\n"
        f"  Body    : {body[:300]}{'...' if len(body) > 300 else ''}\n\n"
        f"Say 'send it' or 'confirm send' to dispatch."
    )


def email_status() -> str:
    """Check if email sending is configured."""
    err = _check_config()
    if err:
        return f"Email sending not configured — {err}"
    server = _get_smtp_server()
    return (
        f"Email sender ready, sir. "
        f"Account: {_EMAIL_ADDRESS} | SMTP: {server}:{_SMTP_PORT}"
    )
