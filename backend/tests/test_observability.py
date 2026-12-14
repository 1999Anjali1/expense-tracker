"""Tests for request IDs, logs, friendly 500 errors, health checks and Sentry."""
import json
import logging

import pytest
import sentry_sdk
from fastapi.testclient import TestClient
from sentry_sdk.transport import Transport
from sqlalchemy.exc import OperationalError

from app import observability
from app.config import settings
from app.database import get_db
from app.main import app
from tests.conftest import BASE_URL


@pytest.fixture
def boom_route():
    """A temporary endpoint that crashes, to see what happens with unexpected errors."""
    @app.get("/api/test-boom")
    def boom(user_id: int = 0):
        if user_id:
            observability.remember_user(user_id)
        raise RuntimeError("database exploded")

    yield
    app.router.routes[:] = [r for r in app.router.routes
                            if getattr(r, "path", "") != "/api/test-boom"]


@pytest.fixture
def crash_client():
    """Unexpected errors are answered with a 500 (and not re-raised inside the test)."""
    return TestClient(app, base_url=BASE_URL, raise_server_exceptions=False)


# ---------- Request IDs ----------
def test_every_response_has_a_request_id(anon_client):
    first = anon_client.get("/api/health").headers["x-request-id"]
    second = anon_client.get("/api/health").headers["x-request-id"]
    assert len(first) == 16 and first != second


def test_a_good_incoming_request_id_is_kept(anon_client):
    response = anon_client.get("/api/health", headers={"X-Request-ID": "trace-abc-12345"})
    assert response.headers["x-request-id"] == "trace-abc-12345"


@pytest.mark.parametrize("bad", ["short", "has spaces in it!!", "x" * 65, "<script>alert</script>"])
def test_odd_incoming_request_ids_are_replaced(anon_client, bad):
    assert anon_client.get("/api/health", headers={"X-Request-ID": bad}).headers[
        "x-request-id"] != bad


# ---------- Logs ----------
def test_access_log_line_has_the_request_id_and_user(client, caplog):
    with caplog.at_level(logging.INFO, logger="app"):
        response = client.get("/api/expenses", params={"secret_token": "abc"})
    line = next(r for r in caplog.records if getattr(r, "path", None) == "/api/expenses")
    assert line.request_id == response.headers["x-request-id"]
    assert (line.status, line.method) == (200, "GET") and line.duration_ms >= 0
    assert line.user_id == client.get("/api/auth/me").json()["id"]
    assert "secret_token" not in line.getMessage()          # query strings are never logged


def test_json_log_format():
    record = logging.LogRecord("app", logging.INFO, __file__, 1, "GET %s", ("/api/x",), None)
    record.request_id, record.user_id, record.status = "abc123", 7, 200
    data = json.loads(observability.JsonFormatter().format(record))
    assert data["message"] == "GET /api/x" and data["request_id"] == "abc123"
    assert (data["user_id"], data["status"], data["level"]) == (7, 200, "INFO")
    assert data["time"].endswith("+00:00")


# ---------- Unexpected errors ----------
def test_a_crash_gives_a_friendly_answer_with_a_reference(boom_route, crash_client, caplog):
    with caplog.at_level(logging.ERROR, logger="app"):
        response = crash_client.get("/api/test-boom")
    body = response.json()
    assert response.status_code == 500
    assert body["detail"] == "Something went wrong on our side."
    assert body["request_id"] == response.headers["x-request-id"]
    assert "database exploded" not in response.text               # no internals for users
    logged = next(r for r in caplog.records if r.levelno == logging.ERROR)
    assert logged.request_id == body["request_id"] and logged.exc_info   # traceback in logs


# ---------- Health ----------
def test_health_shows_the_version(anon_client, monkeypatch):
    monkeypatch.setattr(settings, "release", "d983821abcdef")
    assert anon_client.get("/api/health").json() == {"status": "ok", "version": "d983821"}


def test_ready_checks_the_database(anon_client):
    assert anon_client.get("/api/health/ready").json() == {"status": "ready", "database": "ok"}


def test_ready_reports_a_broken_database(anon_client):
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    saved = app.dependency_overrides[get_db]
    app.dependency_overrides[get_db] = lambda: BrokenSession()
    try:
        response = anon_client.get("/api/health/ready")
    finally:
        app.dependency_overrides[get_db] = saved
    assert response.status_code == 503 and response.json()["database"] == "down"


# ---------- Sentry ----------
class CapturingTransport(Transport):
    """Keeps what would be sent to Sentry, instead of sending it over the internet."""

    def __init__(self, options=None):
        super().__init__(options)
        self.events: list[dict] = []

    def capture_envelope(self, envelope):
        for item in envelope.items:
            if item.type == "event":
                self.events.append(item.payload.json)


def test_sentry_is_off_without_a_dsn(monkeypatch):
    monkeypatch.setattr(settings, "sentry_dsn", "")
    assert observability.init_sentry() is False


def test_sentry_gets_the_error_with_request_id_but_no_private_data(boom_route, crash_client,
                                                                   monkeypatch):
    monkeypatch.setattr(settings, "sentry_dsn", "https://public@example.ingest.sentry.io/1")
    monkeypatch.setattr(settings, "sentry_environment", "test")
    transport = CapturingTransport()
    assert observability.init_sentry(transport=transport) is True
    try:
        response = crash_client.get("/api/test-boom", params={"user_id": 42, "token": "SECRET"},
                                    headers={"Cookie": "refresh_token=SECRET"})
        sentry_sdk.flush()
    finally:
        sentry_sdk.init(dsn=None)                  # turn Sentry off again for other tests
    [event] = transport.events
    assert event["exception"]["values"][-1]["value"] == "database exploded"
    assert event["tags"]["request_id"] == response.json()["request_id"]
    assert event["user"] == {"id": "42"} and event["environment"] == "test"
    assert "SECRET" not in json.dumps(event)                       # no cookie, no query token
