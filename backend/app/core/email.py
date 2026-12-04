"""Email delivery: console backend for development, SMTP for production."""
from __future__ import annotations

import smtplib
from email.message import EmailMessage

from app.core.config import settings
from app.core.logging import get_logger

log = get_logger("email")


def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    if settings.EMAIL_BACKEND == "console" or not settings.SMTP_HOST:
        # Deliberately print the body so verification links are usable in dev.
        print(f"\n=== EMAIL to {to} ===\nSubject: {subject}\n\n{text}\n=== END EMAIL ===\n")
        return
    msg = EmailMessage()
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(text)
    if html:
        msg.add_alternative(html, subtype="html")
    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=15) as s:
        s.starttls()
        if settings.SMTP_USER:
            s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        s.send_message(msg)
    log.info("email_sent", subject=subject)
