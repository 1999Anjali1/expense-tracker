"""Tests for two-factor login: setup, the second login step, backup codes, turning it off."""
import re
from datetime import UTC, datetime, timedelta

import pyotp
import pytest

from app.models import User
from app.routers import auth
from app.security import read_access_token
from app.services import two_factor_service
from tests.conftest import PASSWORD

EMAIL = "anjali@example.com"
FIXED = datetime(2026, 12, 13, 12, 0, 15, tzinfo=UTC)     # the server's (frozen) clock


@pytest.fixture(autouse=True)
def frozen_clock(monkeypatch):
    monkeypatch.setattr(auth, "now", lambda: FIXED)


def code(secret, steps=0):
    """The code the phone would show `steps` x 30 seconds from the frozen time."""
    return pyotp.TOTP(secret).at(FIXED + timedelta(seconds=30 * steps))


@pytest.fixture
def account(anon_client):
    anon_client.post("/api/auth/register", json={"email": EMAIL, "password": PASSWORD})
    token = anon_client.post("/api/auth/login", data={"username": EMAIL,
                                                      "password": PASSWORD}).json()
    anon_client.headers["Authorization"] = f"Bearer {token['access_token']}"
    return anon_client


def turn_on(client):
    setup = client.post("/api/auth/2fa/setup").json()
    codes = client.post("/api/auth/2fa/enable",
                        json={"code": code(setup["secret"], -1)}).json()["backup_codes"]
    return setup["secret"], codes


def password_step(client):
    return client.post("/api/auth/login", data={"username": EMAIL, "password": PASSWORD})


# ---------- Small rules ----------
def test_codes_work_once_and_allow_a_little_clock_drift():
    secret = pyotp.random_base32()
    step = two_factor_service.matching_step(secret, code(secret), FIXED, None)
    assert step is not None
    assert two_factor_service.matching_step(secret, code(secret), FIXED, step) is None  # reused
    assert two_factor_service.matching_step(secret, code(secret, 1), FIXED, step) == step + 1
    assert two_factor_service.matching_step(secret, code(secret, 3), FIXED, None) is None
    assert two_factor_service.matching_step(secret, "12345", FIXED, None) is None


def test_secret_is_encrypted():
    stored = two_factor_service.encrypt("JBSWY3DPEHPK3PXP")
    assert "JBSWY3DPEHPK3PXP" not in stored
    assert two_factor_service.decrypt(stored) == "JBSWY3DPEHPK3PXP"
    assert two_factor_service.decrypt("not-a-real-token") is None


# ---------- Setting it up ----------
def test_setup_gives_a_qr_code(account, db_session):
    setup = account.post("/api/auth/2fa/setup").json()
    assert setup["qr_png"].startswith("data:image/png;base64,")
    assert setup["otpauth_uri"].startswith("otpauth://totp/Smart%20Expense%20Tracker:")
    assert re.fullmatch(r"[A-Z2-7]{32}", setup["secret"])
    stored = db_session.query(User).one().totp_secret
    assert setup["secret"] not in stored                         # encrypted in the database
    assert account.get("/api/auth/me").json()["totp_enabled"] is False   # not yet


def test_enable_with_a_code_gives_ten_backup_codes(account):
    secret, codes = turn_on(account)
    assert len(codes) == 10 and all(re.fullmatch(r"[A-Z2-9]{5}-[A-Z2-9]{5}", c) for c in codes)
    assert account.get("/api/auth/me").json()["totp_enabled"] is True
    assert account.get("/api/auth/2fa/backup-codes/left").json() == 10
    assert account.post("/api/auth/2fa/setup").status_code == 409


def test_enable_with_a_wrong_code(account):
    account.post("/api/auth/2fa/setup")
    response = account.post("/api/auth/2fa/enable", json={"code": "000000"})
    assert response.status_code == 400
    assert account.get("/api/auth/me").json()["totp_enabled"] is False


# ---------- Logging in ----------
def test_password_alone_is_not_enough(account):
    turn_on(account)
    response = password_step(account)
    body = response.json()
    assert response.status_code == 200 and body["two_factor_required"] is True
    assert "access_token" not in body
    # the challenge is not an access token
    assert read_access_token(body["challenge"]) is None
    me = account.get("/api/auth/me", headers={"Authorization": f"Bearer {body['challenge']}"})
    assert me.status_code == 401


def test_login_with_the_code_from_the_app(account):
    secret, _ = turn_on(account)
    challenge = password_step(account).json()["challenge"]
    response = account.post("/api/auth/login/2fa",
                            json={"challenge": challenge, "code": code(secret)})
    assert response.status_code == 200
    token = response.json()["access_token"]
    assert account.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"}).json()[
        "email"] == EMAIL
    # the same code cannot be used again
    again = account.post("/api/auth/login/2fa", json={"challenge": challenge,
                                                      "code": code(secret)})
    assert again.status_code == 401


def test_login_with_a_backup_code_works_once(account):
    _, codes = turn_on(account)
    challenge = password_step(account).json()["challenge"]
    typed = codes[0].lower().replace("-", " ")                     # sloppy typing is fine
    assert account.post("/api/auth/login/2fa",
                        json={"challenge": challenge, "code": typed}).status_code == 200
    assert account.post("/api/auth/login/2fa",
                        json={"challenge": challenge, "code": codes[0]}).status_code == 401
    assert account.get("/api/auth/2fa/backup-codes/left").json() == 9


def test_wrong_codes_count_towards_the_lock(account):
    turn_on(account)
    challenge = password_step(account).json()["challenge"]
    for _ in range(5):
        assert account.post("/api/auth/login/2fa", json={"challenge": challenge,
                                                         "code": "000000"}).status_code == 401
    locked = account.post("/api/auth/login/2fa", json={"challenge": challenge,
                                                       "code": "111111"})
    assert locked.status_code == 429


def test_challenge_expires(account, monkeypatch):
    secret, _ = turn_on(account)
    monkeypatch.setattr(two_factor_service, "CHALLENGE_MINUTES", -1)
    challenge = password_step(account).json()["challenge"]
    response = account.post("/api/auth/login/2fa",
                            json={"challenge": challenge, "code": code(secret)})
    assert response.status_code == 401 and "start again" in response.json()["detail"]


def test_logout_everywhere_cancels_open_challenges(account):
    secret, _ = turn_on(account)
    challenge = password_step(account).json()["challenge"]
    account.post("/api/auth/logout-all")
    response = account.post("/api/auth/login/2fa",
                            json={"challenge": challenge, "code": code(secret)})
    assert response.status_code == 401


# ---------- Managing it ----------
def test_new_backup_codes_replace_the_old_ones(account):
    secret, old = turn_on(account)
    new = account.post("/api/auth/2fa/backup-codes", json={"code": code(secret)}).json()
    assert set(new["backup_codes"]).isdisjoint(old)
    challenge = password_step(account).json()["challenge"]
    assert account.post("/api/auth/login/2fa",
                        json={"challenge": challenge, "code": old[0]}).status_code == 401


def test_turning_off_needs_password_and_code(account):
    secret, _ = turn_on(account)
    wrong_password = account.post("/api/auth/2fa/disable",
                                  json={"password": "nope-nope", "code": code(secret)})
    assert wrong_password.status_code == 400
    wrong_code = account.post("/api/auth/2fa/disable",
                              json={"password": PASSWORD, "code": "000000"})
    assert wrong_code.status_code == 400
    assert account.post("/api/auth/2fa/disable",
                        json={"password": PASSWORD, "code": code(secret)}).status_code == 204
    assert "access_token" in password_step(account).json()       # back to one step


def test_deleting_the_account_with_two_factor(account):
    turn_on(account)
    assert account.request("DELETE", "/api/auth/me",
                           json={"password": PASSWORD}).status_code == 204


@pytest.mark.parametrize(("method", "path", "body"), [
    ("POST", "/api/auth/2fa/setup", None),
    ("PUT", "/api/auth/me/password", {"current_password": PASSWORD, "new_password": "x" * 12}),
    ("DELETE", "/api/auth/me", {"password": PASSWORD}),
])
def test_shared_demo_login_cannot_be_locked(login_as, method, path, body):
    demo = login_as("demo@example.com")
    response = demo.request(method, path, json=body)
    assert response.status_code == 403
    assert "demo account" in response.json()["detail"]
