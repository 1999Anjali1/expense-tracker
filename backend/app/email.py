"""Sending email.

- "console" (default): the email is written to the server log and kept in SENT, so
  development and tests never send real email.
- "brevo": Brevo's HTTP API over HTTPS (port 443). Render's free plan blocks the SMTP
  ports, so an HTTP API is the way that works there.
- "gmail": a small Google Apps Script in the owner's Google account sends the email from
  their Gmail (100 recipients a day). See docs/EMAIL.md.
"""
import json
import logging
import threading
import time
import urllib.request
from collections import defaultdict, deque
from dataclasses import dataclass

from app.config import settings

logger = logging.getLogger("uvicorn.error")

BREVO_URL = "https://api.brevo.com/v3/smtp/email"
GMAIL_SCRIPT_START = "https://script.google.com/macros/s/"
NOBODY_THERE = "@example.com"     # reserved for examples: the demo accounts use it


@dataclass
class Email:
    to: str
    subject: str
    text: str
    html: str


SENT: list[Email] = []          # console backend only: the last emails "sent"


class EmailError(Exception):
    pass


class SendLimit:
    """At most `most` emails per user in `seconds`: nobody can use the app to flood an inbox
    (or use up the owner's daily limit). In memory: the app runs as one process."""

    def __init__(self, most: int, seconds: int) -> None:
        self.most, self.seconds = most, seconds
        self._sent: dict[int, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def allow(self, user_id: int) -> bool:
        now = time.monotonic()
        with self._lock:
            sent = self._sent[user_id]
            while sent and sent[0] <= now - self.seconds:
                sent.popleft()
            if len(sent) >= self.most:
                return False
            sent.append(now)
            return True

    def reset(self) -> None:
        self._sent.clear()


def is_set_up() -> bool:
    """False = emails are only written to the log, so nobody receives them."""
    return settings.email_backend != "console"


def send_email(email: Email) -> None:
    if is_set_up() and email.to.lower().endswith(NOBODY_THERE):
        logger.info("Email to an example address was not sent")
        return
    if settings.email_backend == "brevo":
        _send_with_brevo(email)
        return
    if settings.email_backend == "gmail":
        _send_with_gmail(email)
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


def _send_with_gmail(email: Email) -> None:
    """Apps Script answers 200 even when something went wrong (with a web page), so only the
    script's own {"ok": true} counts as sent. The link and the secret never go into a message."""
    if not settings.gmail_script_url or not settings.gmail_script_secret:
        raise EmailError("Email is not set up: GMAIL_SCRIPT_URL and GMAIL_SCRIPT_SECRET are needed")
    if not (settings.gmail_script_url.startswith(GMAIL_SCRIPT_START)
            and settings.gmail_script_url.endswith("/exec")):
        raise EmailError("GMAIL_SCRIPT_URL must be the web app link: it starts with "
                         f"{GMAIL_SCRIPT_START} and ends with /exec")
    body = {"secret": settings.gmail_script_secret, "to": email.to, "subject": email.subject,
            "text": email.text, "html": email.html, "name": settings.email_from_name}
    request = urllib.request.Request(
        settings.gmail_script_url, data=json.dumps(body).encode(), method="POST",
        headers={"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:   # noqa: S310 (checked)
            answer = json.loads(response.read(10_000))
    except ValueError as error:                    # a web page instead of JSON
        raise EmailError("Google did not run the script. Check that it is deployed with "
                         "access for \"Anyone\"") from error
    except OSError as error:
        status = getattr(error, "code", None)
        raise EmailError(f"Google answered {status}" if status
                         else "Google could not be reached") from error
    if not isinstance(answer, dict) or answer.get("ok") is not True:
        reason = answer.get("error") if isinstance(answer, dict) else None
        raise EmailError(GMAIL_ERRORS.get(str(reason), "The Gmail script could not send it"))


GMAIL_ERRORS = {
    "secret": "The secret in the Gmail script and GMAIL_SCRIPT_SECRET are not the same",
    "quota": "Today's Gmail limit is used up. Try again tomorrow",
}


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
