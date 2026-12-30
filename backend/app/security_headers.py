"""Security headers on every response, so the browser helps to protect the user.

The Content-Security-Policy lets the page load code only from this site. index.html has one
small inline script (it picks the theme before the first paint). That script is allowed by its
hash, which is calculated from the built file, so it can never be out of date.
"""
import base64
import hashlib
import re
from pathlib import Path

from starlette.types import ASGIApp, Message, Receive, Scope, Send

INLINE_SCRIPT = re.compile(r"<script>(.*?)</script>", re.DOTALL)
API_DOCS = ("/docs", "/redoc")      # Swagger and ReDoc load their own code from a CDN


def script_hashes(index: Path) -> list[str]:
    if not index.is_file():
        return []
    return [f"'sha256-{base64.b64encode(hashlib.sha256(code.encode()).digest()).decode()}'"
            for code in INLINE_SCRIPT.findall(index.read_text("utf-8"))]


def content_security_policy(index: Path) -> str:
    return "; ".join([
        "default-src 'self'",
        " ".join(["script-src 'self'", *script_hashes(index)]),
        "style-src 'self' 'unsafe-inline'",     # Angular adds component styles to the page
        "img-src 'self' data: blob:",           # QR code for 2FA, receipt photos
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "frame-ancestors 'none'",
    ])


class SecurityHeadersMiddleware:
    def __init__(self, app: ASGIApp, index: Path) -> None:
        self.app = app
        self.common = [
            (b"x-content-type-options", b"nosniff"),
            (b"x-frame-options", b"DENY"),
            (b"referrer-policy", b"strict-origin-when-cross-origin"),
            (b"permissions-policy", b"geolocation=(), microphone=(), payment=()"),
            (b"strict-transport-security", b"max-age=31536000"),    # browsers use it on HTTPS only
        ]
        self.policy = (b"content-security-policy", content_security_policy(index).encode())

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        extra = self.common if scope["path"].startswith(API_DOCS) else [*self.common, self.policy]

        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                present = {name.lower() for name, _ in headers}
                message["headers"] = headers + [h for h in extra if h[0] not in present]
            await send(message)

        await self.app(scope, receive, send_with_headers)
