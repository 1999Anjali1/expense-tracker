"""Sending email.

- "console" (default): the email is written to the server log and kept in SENT, so
  development and tests never send real email.
- "brevo": Brevo's HTTP API over HTTPS (port 443). Render's free plan blocks the SMTP
  ports, so an HTTP API is the way that works there.
"""
import json
import logging
import urllib.request
from dataclasses import dataclass

from app.config import settings

logger = logging.getLogger("uvicorn.error")

BREVO_URL = "https://api.brevo.com/v3/smtp/email"


@dataclass
class Email:
    to: str
    subject: str
    text: str
    html: str


SENT: list[Email] = []          # console backend only: the last emails "sent"


class EmailError(Exception):
    pass


def send_email(email: Email) -> None:
    if settings.email_backend == "brevo":
        _send_with_brevo(email)
        return
    SENT.append(email)
    del SENT[:-50]
    logger.info("EMAIL (console) to %s: %s\n%s", email.to, email.subject, email.text)


def _send_with_brevo(email: Email) -> None:
    if not settings.brevo_api_key or not settings.email_from:
        raise EmailError("Email is not set up: BREVO_API_KEY and EMAIL_FROM are needed")
    body = {
        "sender": {"name": settings.email_from_name, "email": settings.email_from},
        "to": [{"email": email.to}],
        "subject": email.subject,
        "textContent": email.text,
        "htmlContent": email.html,
    }
    request = urllib.request.Request(
        BREVO_URL, data=json.dumps(body).encode(), method="POST",
        headers={"api-key": settings.brevo_api_key, "content-type": "application/json",
                 "accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=15) as response:   # noqa: S310 (fixed URL)
            if response.status >= 300:
                raise EmailError(f"Brevo answered {response.status}")
    except OSError as error:                       # network problems and HTTP errors
        raise EmailError(f"Could not send the email: {error}") from error


def send_safely(email: Email) -> bool:
    """For background work: log a failure instead of crashing. True if it was sent."""
    try:
        send_email(email)
        return True
    except EmailError:
        logger.exception("Sending an email to %s failed", email.to)
        return False


def page(title: str, paragraphs: list[str], button: tuple[str, str] | None = None) -> str:
    """A small, plain HTML email that looks fine in every mail app."""
    parts = [f'<p style="margin:0 0 12px">{p}</p>' for p in paragraphs]
    if button:
        label, url = button
        parts.append(
            f'<p style="margin:20px 0"><a href="{url}" style="background:#1f4e79;color:#fff;'
            f'padding:10px 18px;border-radius:6px;text-decoration:none">{label}</a></p>')
    return (
        '<div style="font-family:Arial,sans-serif;max-width:520px;margin:auto;color:#222">'
        f'<h2 style="color:#1f4e79">{title}</h2>{"".join(parts)}'
        '<p style="color:#888;font-size:12px;margin-top:24px">Smart Expense Tracker</p></div>'
    )
