"""Tests for refresh tokens (httpOnly cookie), rotation, reuse detection and logging out."""
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.models import RefreshToken
from app.services import session_service
from tests.conftest import BASE_URL, PASSWORD

EMAIL = "anjali@example.com"


@pytest.fixture
def browser(anon_client):
    """A client that registered and logged in, holding the refresh cookie like a browser."""
    anon_client.post("/api/auth/register", json={"email": EMAIL, "password": PASSWORD})
    return anon_client


def login(client, user_agent="Test browser"):
    response = client.post("/api/auth/login", data={"username": EMAIL, "password": PASSWORD},
                           headers={"User-Agent": user_agent})
    assert response.status_code == 200
    return response


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def cookie_header(raw):
    return {"Cookie": f"refresh_token={raw}"}


def new_browser():
    return TestClient(app, base_url=BASE_URL)


# ---------- The cookie ----------
def test_login_sets_a_safe_refresh_cookie(browser):
    response = login(browser)
    cookie = response.headers["set-cookie"].lower()
    assert "refresh_token=" in cookie
    for flag in ("httponly", "secure", "samesite=strict", "path=/api/auth"):
        assert flag in cookie
    body = response.json()
    assert body["token_type"] == "bearer" and body["expires_in"] == 15 * 60
    assert "refresh" not in response.text                           # never in the JSON body


def test_cookie_is_not_secure_on_localhost(anon_client):
    local = TestClient(app, base_url="http://localhost")
    local.post("/api/auth/register", json={"email": EMAIL, "password": PASSWORD})
    response = local.post("/api/auth/login", data={"username": EMAIL, "password": PASSWORD})
    assert "secure" not in response.headers["set-cookie"].lower()  # so local dev works on http


def test_only_a_hash_is_stored(browser, db_session):
    login(browser)
    raw = browser.cookies.get("refresh_token")
    stored = db_session.query(RefreshToken).one()
    assert stored.token_hash == session_service.hash_token(raw) and stored.token_hash != raw


# ---------- Refresh ----------
def test_refresh_gives_a_new_access_token_and_rotates_the_cookie(browser):
    login(browser)
    first_cookie = browser.cookies.get("refresh_token")

    response = browser.post("/api/auth/refresh")

    assert response.status_code == 200
    token = response.json()["access_token"]
    assert browser.get("/api/auth/me", headers=bearer(token)).json()["email"] == EMAIL
    assert browser.cookies.get("refresh_token") != first_cookie     # rotated


def test_refresh_without_a_cookie(anon_client):
    response = anon_client.post("/api/auth/refresh")
    assert response.status_code == 401


def test_reusing_an_old_refresh_token_ends_all_sessions(browser, db_session):
    access = login(browser).json()["access_token"]
    stolen = browser.cookies.get("refresh_token")
    assert browser.post("/api/auth/refresh").status_code == 200      # real user refreshes

    # make the old token look like it was replaced long ago (outside the grace period)
    old = db_session.query(RefreshToken).filter_by(
        token_hash=session_service.hash_token(stolen)).one()
    old.revoked_at = datetime.now(UTC) - timedelta(minutes=5)
    db_session.commit()

    attacker = new_browser()
    response = attacker.post("/api/auth/refresh", headers=cookie_header(stolen))
    assert response.status_code == 401

    # everything is logged out: the real user's new cookie AND the old access token
    assert browser.post("/api/auth/refresh").status_code == 401
    assert browser.get("/api/auth/me", headers=bearer(access)).status_code == 401


def test_two_tabs_refreshing_at_once_is_not_an_attack(browser):
    login(browser)
    old_cookie = browser.cookies.get("refresh_token")
    assert browser.post("/api/auth/refresh").status_code == 200      # tab 1

    tab2 = new_browser()
    response = tab2.post("/api/auth/refresh", headers=cookie_header(old_cookie))  # tab 2
    assert response.status_code == 200
    assert "set-cookie" not in response.headers                       # keeps tab 1's new cookie
    assert browser.post("/api/auth/refresh").status_code == 200       # still logged in


def test_expired_refresh_token(browser, db_session):
    login(browser)
    db_session.query(RefreshToken).update(
        {"expires_at": datetime.now(UTC) - timedelta(seconds=1)})
    db_session.commit()
    assert browser.post("/api/auth/refresh").status_code == 401


# ---------- Logging out ----------
def test_logout_ends_this_session_only(browser):
    login(browser)
    phone = new_browser()
    login(phone, "Phone")

    assert browser.post("/api/auth/logout").status_code == 204
    assert browser.post("/api/auth/refresh").status_code == 401
    assert phone.post("/api/auth/refresh").status_code == 200


def test_logout_all_ends_every_session_and_every_access_token(browser):
    access = login(browser).json()["access_token"]
    phone = new_browser()
    phone_access = login(phone, "Phone").json()["access_token"]

    assert browser.post("/api/auth/logout-all", headers=bearer(access)).status_code == 204

    assert browser.post("/api/auth/refresh").status_code == 401
    assert phone.post("/api/auth/refresh").status_code == 401
    assert phone.get("/api/auth/me", headers=bearer(phone_access)).status_code == 401
    # logging in again works and gives a working token
    fresh = login(browser).json()["access_token"]
    assert browser.get("/api/auth/me", headers=bearer(fresh)).status_code == 200


def test_password_change_logs_out_other_devices_but_not_this_one(browser):
    access = login(browser).json()["access_token"]
    phone = new_browser()
    login(phone, "Phone")
    response = browser.put("/api/auth/me/password", headers=bearer(access),
                           json={"current_password": PASSWORD, "new_password": "new-pass-789"})
    new_access = response.json()["access_token"]

    assert phone.post("/api/auth/refresh").status_code == 401                 # other device out
    assert browser.get("/api/auth/me", headers=bearer(access)).status_code == 401   # old token
    assert browser.get("/api/auth/me", headers=bearer(new_access)).status_code == 200
    assert browser.post("/api/auth/refresh").status_code == 200               # this one stays


# ---------- Sessions list ----------
def test_list_and_end_sessions(browser):
    access = login(browser, "Mac Chrome").json()["access_token"]
    phone = new_browser()
    login(phone, "iPhone Safari")

    sessions = browser.get("/api/auth/sessions", headers=bearer(access)).json()
    assert {s["user_agent"] for s in sessions} == {"Mac Chrome", "iPhone Safari"}
    assert [s["current"] for s in sessions if s["user_agent"] == "Mac Chrome"] == [True]

    phone_id = next(s["id"] for s in sessions if s["user_agent"] == "iPhone Safari")
    assert browser.delete(f"/api/auth/sessions/{phone_id}",
                          headers=bearer(access)).status_code == 204
    assert phone.post("/api/auth/refresh").status_code == 401
    assert browser.delete(f"/api/auth/sessions/{phone_id}",
                          headers=bearer(access)).status_code == 404


def test_cannot_end_another_users_session(browser, login_as):
    login(browser)
    session_id = browser.get("/api/auth/sessions", headers=bearer(
        browser.post("/api/auth/refresh").json()["access_token"])).json()[0]["id"]
    other = login_as("other@example.com")
    assert other.delete(f"/api/auth/sessions/{session_id}").status_code == 404


def test_purge_old_tokens(browser, db_session):
    login(browser)
    db_session.query(RefreshToken).update(
        {"expires_at": datetime.now(UTC) - timedelta(days=2)})
    db_session.commit()
    assert session_service.purge_old(db_session, datetime.now(UTC)) == 1
