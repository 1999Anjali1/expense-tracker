"""Tests for "forgot password", bill reminders and the email sender."""
import io
import json
import re
from datetime import UTC, date, datetime, timedelta

import pytest

from app import email as email_module
from app.config import settings
from app.models import PasswordResetToken, RecurringExpense, User
from app.services.reminder_service import send_bill_reminders
from tests.conftest import PASSWORD

EMAIL = "anjali@example.com"
NEW_PASSWORD = "brand-new-pass-1"


@pytest.fixture(autouse=True)
def empty_outbox():
    email_module.SENT.clear()
    yield
    email_module.SENT.clear()


def link_token(sent):
    return re.search(r"token=([\w-]+)", sent.text).group(1)


def login_status(client, password):
    return client.post("/api/auth/login",
                       data={"username": EMAIL, "password": password}).status_code


@pytest.fixture
def registered(anon_client):
    anon_client.post("/api/auth/register", json={"email": EMAIL, "password": PASSWORD})
    return anon_client


# ---------- Forgot password ----------
def test_forgot_password_sends_a_link(registered):
    response = registered.post("/api/auth/forgot-password", json={"email": EMAIL.upper()})
    assert response.status_code == 202
    [sent] = email_module.SENT
    assert sent.to == EMAIL and sent.subject == "Reset your password"
    assert "https://testserver/reset-password?token=" in sent.text
    assert "30 minutes" in sent.text and "Choose a new password" in sent.html


def test_same_answer_for_unknown_emails(registered):
    known = registered.post("/api/auth/forgot-password", json={"email": EMAIL})
    unknown = registered.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()                 # no way to tell who has an account
    assert len(email_module.SENT) == 1


def test_reset_password_with_the_link(registered):
    old_access = registered.post("/api/auth/login", data={
        "username": EMAIL, "password": PASSWORD}).json()["access_token"]
    registered.post("/api/auth/forgot-password", json={"email": EMAIL})
    token = link_token(email_module.SENT[0])

    response = registered.post("/api/auth/reset-password",
                               json={"token": token, "new_password": NEW_PASSWORD})

    assert response.status_code == 204
    assert login_status(registered, PASSWORD) == 401
    assert login_status(registered, NEW_PASSWORD) == 200
    # every device was logged out
    me = registered.get("/api/auth/me", headers={"Authorization": f"Bearer {old_access}"})
    assert me.status_code == 401
    # the link works only once
    again = registered.post("/api/auth/reset-password",
                            json={"token": token, "new_password": "another-pass-2"})
    assert again.status_code == 400


def test_an_older_link_stops_working_after_a_reset(registered):
    for _ in range(2):
        registered.post("/api/auth/forgot-password", json={"email": EMAIL})
    first, second = (link_token(sent) for sent in email_module.SENT)
    registered.post("/api/auth/reset-password", json={"token": second,
                                                      "new_password": NEW_PASSWORD})
    response = registered.post("/api/auth/reset-password",
                               json={"token": first, "new_password": "another-pass-2"})
    assert response.status_code == 400


def test_expired_link(registered, db_session):
    registered.post("/api/auth/forgot-password", json={"email": EMAIL})
    db_session.query(PasswordResetToken).update(
        {"expires_at": datetime.now(UTC) - timedelta(seconds=1)})
    db_session.commit()
    response = registered.post("/api/auth/reset-password", json={
        "token": link_token(email_module.SENT[0]), "new_password": NEW_PASSWORD})
    assert response.status_code == 400 and "expired" in response.json()["detail"]


def test_wrong_token_and_weak_password(registered):
    bad = registered.post("/api/auth/reset-password",
                          json={"token": "x" * 40, "new_password": NEW_PASSWORD})
    assert bad.status_code == 400
    weak = registered.post("/api/auth/reset-password",
                           json={"token": "x" * 40, "new_password": "short"})
    assert weak.status_code == 422


def test_at_most_three_emails_an_hour(registered):
    for _ in range(5):
        assert registered.post("/api/auth/forgot-password",
                               json={"email": EMAIL}).status_code == 202
    assert len(email_module.SENT) == 3


def test_app_url_setting_is_used_for_links(registered, monkeypatch):
    monkeypatch.setattr(settings, "app_url", "https://my-site.example.com/")
    registered.post("/api/auth/forgot-password", json={"email": EMAIL})
    assert "https://my-site.example.com/reset-password?token=" in email_module.SENT[0].text


# ---------- Settings: reminders and test email ----------
def test_turn_reminders_on_without_changing_the_currency(client):
    assert client.get("/api/auth/me").json()["bill_reminders"] is False
    client.patch("/api/auth/me", json={"currency": "USD"})
    me = client.patch("/api/auth/me", json={"bill_reminders": True}).json()
    assert (me["bill_reminders"], me["currency"]) == (True, "USD")


def test_test_email_says_when_email_is_off(client):
    response = client.post("/api/auth/me/test-email")
    assert response.status_code == 409
    assert response.json()["detail"] == "Email is not set up yet, so nothing was sent."
    assert email_module.SENT == []


def test_test_email_reports_a_missing_setup(login_as, monkeypatch):
    client = login_as("someone@mail.example.org")
    monkeypatch.setattr(settings, "email_backend", "brevo")
    monkeypatch.setattr(settings, "brevo_api_key", "")
    response = client.post("/api/auth/me/test-email")
    assert response.status_code == 502 and "BREVO_API_KEY" in response.json()["detail"]


# ---------- Bill reminders (the background job's part) ----------
# A "today" that is always in the future: the app's real clock must never reach these due
# dates, or it would record the bills as paid and move them on before the test looks.
TODAY = date.today() + timedelta(days=60)


def add_bill(client, description, due, amount=100):
    data = {"amount": amount, "category": "Bills", "description": description,
            "spent_on": due.isoformat()}
    assert client.post("/api/recurring", json=data).status_code == 201


def turn_on(db_session):
    db_session.query(User).update({"bill_reminders": True})
    db_session.commit()


def test_reminds_once_about_bills_due_soon(client, db_session):
    turn_on(db_session)
    add_bill(client, "Rent", date(2099, 1, 1))          # far away (and in the future for the API)
    db_session.query(RecurringExpense).update({"next_due": TODAY + timedelta(days=2)})
    db_session.commit()
    add_bill(client, "Gym", date(2099, 1, 1), amount=250)
    db_session.query(RecurringExpense).filter_by(description="Gym").update(
        {"next_due": TODAY + timedelta(days=10)})        # too far for a reminder
    db_session.commit()

    assert send_bill_reminders(db_session, TODAY, "https://app.example.com") == 1
    [sent] = email_module.SENT
    assert "Rent" in sent.text and "Gym" not in sent.text
    assert "https://app.example.com/recurring" in sent.text
    assert send_bill_reminders(db_session, TODAY, "https://app.example.com") == 0   # only once


def test_no_reminders_when_turned_off(client, db_session):
    add_bill(client, "Rent", date(2099, 1, 1))
    db_session.query(RecurringExpense).update({"next_due": TODAY})
    db_session.commit()
    assert send_bill_reminders(db_session, TODAY, "https://x") == 0


def test_failed_email_is_tried_again_next_time(client, db_session, monkeypatch):
    turn_on(db_session)
    add_bill(client, "Rent", date(2099, 1, 1))
    db_session.query(RecurringExpense).update({"next_due": TODAY})
    db_session.commit()
    monkeypatch.setattr("app.services.reminder_service.send_safely", lambda email: False)
    assert send_bill_reminders(db_session, TODAY, "https://x") == 0
    monkeypatch.undo()
    assert send_bill_reminders(db_session, TODAY, "https://x") == 1


# ---------- Brevo sender ----------
def test_brevo_request(monkeypatch):
    calls = []

    class Answer:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout):
        calls.append((request, timeout))
        return Answer()

    monkeypatch.setattr(settings, "email_backend", "brevo")
    monkeypatch.setattr(settings, "brevo_api_key", "key-123")
    monkeypatch.setattr(settings, "email_from", "me@example.com")
    monkeypatch.setattr(email_module.urllib.request, "urlopen", fake_urlopen)

    email_module.send_email(email_module.Email("you@mail.example.org", "Hi", "text", "<p>html</p>"))

    request, timeout = calls[0]
    body = json.loads(request.data)
    assert request.full_url == "https://api.brevo.com/v3/smtp/email" and timeout == 15
    assert request.get_header("Api-key") == "key-123"
    assert body["sender"]["email"] == "me@example.com" and body["to"] == [{"email":
                                                                          "you@mail.example.org"}]
    assert email_module.SENT == []                       # nothing went to the console outbox


def test_brevo_network_error(monkeypatch):
    def broken(request, timeout):
        raise OSError("no network")

    monkeypatch.setattr(settings, "email_backend", "brevo")
    monkeypatch.setattr(settings, "brevo_api_key", "key-123")
    monkeypatch.setattr(settings, "email_from", "me@example.com")
    monkeypatch.setattr(email_module.urllib.request, "urlopen", broken)
    assert email_module.send_safely(email_module.Email("a@b.c", "s", "t", "h")) is False


# ---------- Gmail sender (Apps Script) ----------
SCRIPT = "https://script.google.com/macros/s/abc/exec"
MAIL = email_module.Email("you@mail.example.org", "Hi", "text", "<p>html</p>")


@pytest.fixture
def gmail(monkeypatch):
    """Turns the Gmail sender on. `gmail.reply` is what Google answers; `gmail.calls` = requests."""
    class Fake:
        reply = b'{"ok": true}'
        calls: list = []

        def __call__(self, request, timeout):
            self.calls.append(request)
            if isinstance(self.reply, Exception):
                raise self.reply
            return io.BytesIO(self.reply)

    fake = Fake()
    fake.calls = []
    monkeypatch.setattr(settings, "email_backend", "gmail")
    monkeypatch.setattr(settings, "gmail_script_url", SCRIPT)
    monkeypatch.setattr(settings, "gmail_script_secret", "s3cret")
    monkeypatch.setattr(email_module.urllib.request, "urlopen", fake)
    return fake


def test_gmail_request(gmail):
    email_module.send_email(MAIL)
    [request] = gmail.calls
    assert request.full_url == SCRIPT and request.get_method() == "POST"
    assert json.loads(request.data) == {
        "secret": "s3cret", "to": "you@mail.example.org", "subject": "Hi", "text": "text",
        "html": "<p>html</p>", "name": "Smart Expense Tracker"}


@pytest.mark.parametrize(("reply", "message"), [
    (b'{"ok": false, "error": "secret"}', "are not the same"),
    (b'{"ok": false, "error": "quota"}', "limit is used up"),
    (b'{"ok": false, "error": "failed"}', "could not send it"),
    (b"[]", "could not send it"),
    (b"<html>Sign in</html>", "Anyone"),              # deployed for "Only myself"
    (b"\xff\xfe", "Anyone"),
    (OSError("no network"), "could not be reached"),
])
def test_gmail_problems_are_never_reported_as_sent(gmail, reply, message):
    gmail.reply = reply
    with pytest.raises(email_module.EmailError, match=message) as error:
        email_module.send_email(MAIL)
    assert "s3cret" not in str(error.value) and SCRIPT not in str(error.value)
    assert email_module.send_safely(MAIL) is False


@pytest.mark.parametrize("url", ["", "https://evil.test/macros/s/abc/exec",
                                 "https://script.google.com/macros/s/abc/dev"])
def test_gmail_needs_the_right_link(gmail, monkeypatch, url):
    monkeypatch.setattr(settings, "gmail_script_url", url)
    with pytest.raises(email_module.EmailError):
        email_module.send_email(MAIL)
    assert gmail.calls == []                              # the secret went nowhere


def test_test_email_goes_out_but_not_endlessly(gmail, login_as):
    client = login_as("someone@mail.example.org")
    answers = [client.post("/api/auth/me/test-email").status_code for _ in range(6)]
    assert answers == [202] * 5 + [429]
    assert len(gmail.calls) == 5


def test_strangers_cannot_send_email_from_the_demo(gmail, login_as):
    demo = login_as("demo@example.com")
    assert demo.post("/api/auth/me/test-email").status_code == 403
    demo.post("/api/household", json={"name": "Home"})
    invite = demo.post("/api/household/invites", json={"email": "victim@mail.example.org"}).json()
    assert "token=" in invite["link"] and invite["emailed"] is False
    demo.post("/api/auth/forgot-password", json={"email": "demo@example.com"})
    assert gmail.calls == []


def test_invites_are_limited_and_names_cannot_add_html(gmail, login_as):
    owner = login_as("owner@mail.example.org")
    owner.post("/api/household", json={"name": "<a href=x>Win</a>"})
    codes = []
    for _ in range(21):                                   # invite, cancel, invite again ...
        response = owner.post("/api/household/invites", json={"email": "friend@mail.example.org"})
        codes.append(response.status_code)
    assert codes == [201] * 20 + [429]
    html = json.loads(gmail.calls[0].data)["html"]
    assert "<a href=x>" not in html and "&lt;a href=x&gt;" in html
