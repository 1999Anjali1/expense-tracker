"""Tests for slowing down password guessing (HTTP 429 after too many failed logins)."""
from datetime import UTC, datetime, timedelta

import pytest

from app.config import settings
from app.models import LoginAttempt
from app.services import login_guard
from tests.conftest import PASSWORD

EMAIL = "anjali@example.com"


@pytest.fixture
def account(anon_client):
    anon_client.post("/api/auth/register", json={"email": EMAIL, "password": PASSWORD})
    return anon_client


def attempt(client, password, email=EMAIL, headers=None):
    return client.post("/api/auth/login", data={"username": email, "password": password},
                       headers=headers or {})


def test_five_wrong_passwords_then_wait(account):
    for _ in range(5):
        assert attempt(account, "wrong-password").status_code == 401
    locked = attempt(account, PASSWORD)                     # even the right one must wait
    assert locked.status_code == 429
    assert locked.json()["detail"] == "Too many failed attempts. Try again in 15 minutes."
    assert 1 <= int(locked.headers["retry-after"]) <= 15 * 60


def test_success_clears_the_failures(account):
    for _ in range(4):
        attempt(account, "wrong-password")
    assert attempt(account, PASSWORD).status_code == 200
    for _ in range(4):                                       # a fresh count of 4 is fine again
        assert attempt(account, "wrong-password").status_code == 401
    assert attempt(account, PASSWORD).status_code == 200


def test_lock_ends_after_the_window(account, db_session):
    for _ in range(5):
        attempt(account, "wrong-password")
    assert attempt(account, PASSWORD).status_code == 429
    db_session.query(LoginAttempt).update(
        {"created_at": datetime.now(UTC) - timedelta(minutes=16)})
    db_session.commit()
    assert attempt(account, PASSWORD).status_code == 200


def test_other_accounts_are_not_affected(account):
    account.post("/api/auth/register", json={"email": "other@example.com",
                                             "password": PASSWORD})
    for _ in range(5):
        attempt(account, "wrong-password")
    assert attempt(account, PASSWORD, email="other@example.com").status_code == 200


def test_unknown_emails_are_limited_the_same_way(anon_client):
    """Same answers for an account that does not exist: nothing is revealed."""
    for _ in range(5):
        assert attempt(anon_client, "x", email="nobody@example.com").status_code == 401
    assert attempt(anon_client, "x", email="nobody@example.com").status_code == 429


def test_email_case_does_not_bypass_the_limit(account):
    for _ in range(5):
        attempt(account, "wrong-password", email=EMAIL.upper())
    assert attempt(account, PASSWORD).status_code == 429


# ---------- Per IP address ----------
def test_one_address_trying_many_accounts(anon_client, monkeypatch):
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    monkeypatch.setattr(settings, "login_max_failures_per_ip", 3)
    attacker = {"X-Forwarded-For": "203.0.113.7"}
    for i in range(3):
        attempt(anon_client, "123456", email=f"victim{i}@example.com", headers=attacker)
    blocked = attempt(anon_client, "123456", email="victim9@example.com", headers=attacker)
    assert blocked.status_code == 429
    other_address = {"X-Forwarded-For": "198.51.100.4"}
    assert attempt(anon_client, "123456", email="victim9@example.com",
                   headers=other_address).status_code == 401


def test_a_faked_address_does_not_help(anon_client, monkeypatch):
    """Render appends the real address; a fake one the client sends first is ignored."""
    monkeypatch.setattr(settings, "trusted_proxy_hops", 1)
    monkeypatch.setattr(settings, "login_max_failures_per_ip", 3)
    for i in range(3):
        fake = {"X-Forwarded-For": f"10.0.0.{i}, 203.0.113.7"}
        attempt(anon_client, "123456", email=f"victim{i}@example.com", headers=fake)
    response = attempt(anon_client, "123456", email="victim9@example.com",
                       headers={"X-Forwarded-For": "10.9.9.9, 203.0.113.7"})
    assert response.status_code == 429


@pytest.mark.parametrize(("hops", "header", "expected"), [
    (0, None, "testclient"),                     # no proxy: the direct address
    (0, "1.2.3.4", None),                        # untrusted proxy header: don't guess
    (1, "1.2.3.4", "1.2.3.4"),
    (1, "6.6.6.6, 1.2.3.4", "1.2.3.4"),          # only the entry our proxy added
    (2, "1.2.3.4, 10.0.0.1", "1.2.3.4"),
    (2, "1.2.3.4", None),                        # fewer entries than proxies: unknown
])
def test_client_ip(monkeypatch, hops, header, expected):
    from starlette.requests import Request

    monkeypatch.setattr(settings, "trusted_proxy_hops", hops)
    headers = [(b"x-forwarded-for", header.encode())] if header else []
    request = Request({"type": "http", "headers": headers, "client": ("testclient", 5000)})
    assert login_guard.client_ip(request) == expected


def test_old_attempts_are_cleaned_up(db_session):
    now = datetime.now(UTC)
    db_session.add_all([LoginAttempt(email="a@b.c", ip=None, created_at=now - timedelta(days=2)),
                        LoginAttempt(email="a@b.c", ip=None, created_at=now)])
    db_session.commit()
    assert login_guard.purge_old(db_session, now) == 1
    assert db_session.query(LoginAttempt).count() == 1


def test_wait_message():
    assert login_guard.wait_message(30) == "Too many failed attempts. Try again in 1 minute."
    assert login_guard.wait_message(601) == "Too many failed attempts. Try again in 11 minutes."
