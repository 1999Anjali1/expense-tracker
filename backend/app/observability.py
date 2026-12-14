"""Logs, request IDs and error reporting (Sentry).

- Every request gets an ID (from the X-Request-ID header, or a new one). It goes back in the
  response header and onto EVERY log line written while handling that request, so all the
  lines of one request can be found together, and a user can quote it ("Reference: ...").
- LOG_FORMAT=json writes one JSON object per line (easy to search in Render's logs);
  "text" (default) is easier to read on your own computer.
- Sentry is turned on only when SENTRY_DSN is set. It never receives emails, cookies,
  request bodies, query strings (reset and invite links have tokens in them) or the
  local variables of the code (they could hold any of those).
"""
import json
import logging
import re
import time
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

import sentry_sdk
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.config import settings


class RequestInfo:
    """What we know about the current request. One shared object per request, so a value
    set in a worker thread (e.g. the logged-in user) is seen by the middleware too."""

    __slots__ = ("request_id", "user_id")

    def __init__(self, request_id: str):
        self.request_id = request_id
        self.user_id: int | None = None


current: ContextVar[RequestInfo | None] = ContextVar("current_request", default=None)

logger = logging.getLogger("app")
SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")    # don't trust odd values from outside


# ---------- Logging ----------
class ContextFilter(logging.Filter):
    """Adds the current request ID and user ID to every log record."""

    def filter(self, record: logging.LogRecord) -> bool:
        info = current.get()
        record.request_id = info.request_id if info else "-"
        record.user_id = info.user_id if info else None
        return True


class JsonFormatter(logging.Formatter):
    FIELDS = ("method", "path", "status", "duration_ms")

    def format(self, record: logging.LogRecord) -> str:
        data: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "request_id": getattr(record, "request_id", "-"),
        }
        user_id = getattr(record, "user_id", None)
        if user_id is not None:
            data["user_id"] = user_id
        for field in self.FIELDS:
            if hasattr(record, field):
                data[field] = getattr(record, field)
        if record.exc_info:
            data["error"] = self.formatException(record.exc_info)
        return json.dumps(data, ensure_ascii=False)


TEXT_FORMAT = "%(asctime)s %(levelname)-7s [%(request_id)s] %(name)s: %(message)s"


def configure_logging() -> None:
    """One handler for our logs and uvicorn's, in the chosen format."""
    handler = logging.StreamHandler()
    handler.addFilter(ContextFilter())
    handler.setFormatter(JsonFormatter() if settings.log_format == "json"
                         else logging.Formatter(TEXT_FORMAT))
    for name in ("app", "uvicorn", "uvicorn.error"):
        log = logging.getLogger(name)
        log.handlers = [handler]
        log.setLevel(settings.log_level)
        log.propagate = False
    # Our own access line (below) has the request ID and duration; uvicorn's would repeat it.
    logging.getLogger("uvicorn.access").disabled = True


# ---------- Request IDs and access log ----------
class RequestContextMiddleware:
    """Plain ASGI middleware (works with streaming responses too)."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        incoming = dict(scope["headers"]).get(b"x-request-id", b"").decode("latin-1")
        request_id = incoming if SAFE_ID.match(incoming) else uuid.uuid4().hex[:16]
        token = current.set(RequestInfo(request_id))
        sentry_sdk.set_tag("request_id", request_id)
        started = time.perf_counter()
        status = 500
        response_started = False

        async def send_with_id(message: Message) -> None:
            nonlocal status, response_started
            if message["type"] == "http.response.start":
                status, response_started = message["status"], True
                message["headers"] = [*message.get("headers", []),
                                      (b"x-request-id", request_id.encode())]
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception as exc:
            # A crash we did not plan for. Handled HERE, while the request ID is still known.
            logger.error("Unexpected error on %s %s", scope["method"], scope["path"],
                         exc_info=exc)
            sentry_sdk.capture_exception(exc)
            if response_started:            # too late to send a nice answer
                raise
            await JSONResponse(
                status_code=500,
                content={"detail": "Something went wrong on our side.",
                         "request_id": request_id},
            )(scope, receive, send_with_id)
        finally:
            path = scope["path"]               # the path only: query strings may hold tokens
            if path.startswith("/api/"):
                duration = round((time.perf_counter() - started) * 1000, 1)
                level = logging.WARNING if status >= 500 else logging.INFO
                logger.log(level, "%s %s -> %s (%.1f ms)", scope["method"], path, status,
                           duration, extra={"method": scope["method"], "path": path,
                                            "status": status, "duration_ms": duration})
            current.reset(token)


def remember_user(user_id: int) -> None:
    """Called once the logged-in user is known: their ID (never the email) goes into logs
    and Sentry reports for the rest of the request."""
    info = current.get()
    if info is not None:
        info.user_id = user_id
    sentry_sdk.set_user({"id": str(user_id)})


# ---------- Sentry ----------
def init_sentry(transport: Any = None) -> bool:
    """Turn on error reporting if SENTRY_DSN is set. Returns True when it is on."""
    if not settings.sentry_dsn:
        return False
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.sentry_environment,
        release=settings.release or None,
        traces_sample_rate=settings.sentry_traces_sample_rate,
        transport=transport,
        data_collection={
            "user_info": False,                 # no emails or IP addresses
            "cookies": {"mode": "off"},          # the refresh-token cookie stays private
            "http_bodies": [],                   # no passwords or other form data
            "url_query_params": {"mode": "off"},  # reset/invite links carry tokens
            # Local variables of each stack frame would include the raw request (cookies,
            # tokens). The report still shows the file and line of every step.
            "stack_frame_variables": False,
        },
    )
    return True


def install(app: FastAPI) -> None:
    app.add_middleware(RequestContextMiddleware)
