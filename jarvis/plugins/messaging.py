"""
J.A.R.V.I.S. — Messaging Plugin
WhatsApp  : pywhatkit (opens WhatsApp Web, no unofficial API needed)
Email     : smtplib  (Gmail / any SMTP)
"""

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from config import EMAIL_ADDRESS, EMAIL_APP_PASSWORD as EMAIL_PASSWORD, SMTP_HOST, SMTP_PORT


class MessagingPlugin:

    # ── WhatsApp ──────────────────────────────────────────────────────────────

    @staticmethod
    def send_whatsapp(phone_number: str, message: str) -> str:
        """
        Send a WhatsApp message via pywhatkit (opens WhatsApp Web in browser).
        phone_number must be in international format: +91XXXXXXXXXX
        """
        try:
            import pywhatkit as kit  # type: ignore
            from datetime import datetime, timedelta
            target = datetime.now() + timedelta(minutes=2)
            kit.sendwhatmsg(
                phone_number,
                message,
                target.hour,
                target.minute,
                wait_time=20,
                tab_close=True,
                close_time=3,
            )
            return (
                f"WhatsApp message scheduled for {phone_number}, sir. "
                "Your browser will open in approximately two minutes."
            )
        except ImportError:
            return "pywhatkit is not installed. Run: pip install pywhatkit"
        except Exception as e:
            return f"WhatsApp delivery failed: {e}"

    # ── Email ─────────────────────────────────────────────────────────────────

    @staticmethod
    def send_email(to_email: str, subject: str, body: str) -> str:
        """Send an email via SMTP. Configure EMAIL_ADDRESS and EMAIL_PASSWORD in .env."""
        if not EMAIL_ADDRESS or not EMAIL_PASSWORD:
            return (
                "Email credentials are not configured, sir. "
                "Add EMAIL_ADDRESS and EMAIL_PASSWORD to your .env file."
            )
        try:
            msg             = MIMEMultipart()
            msg["From"]     = EMAIL_ADDRESS
            msg["To"]       = to_email
            msg["Subject"]  = subject
            msg.attach(MIMEText(body, "plain"))

            with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as server:
                server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
                server.send_message(msg)

            return f"Email dispatched to {to_email} with subject '{subject}', sir."
        except smtplib.SMTPAuthenticationError:
            return (
                "Email authentication failed, sir. "
                "For Gmail, use an App Password — not your regular password."
            )
        except Exception as e:
            return f"Email delivery failed: {e}"
