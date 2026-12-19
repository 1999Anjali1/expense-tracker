"""Tests for expenses paid in another currency and the exchange-rate lookup.

The rate website is never called in tests: `_download` is replaced by a fake.
"""
from datetime import date

import pytest

from app.config import settings
from app.services import rate_service

RATES = {"inr": {"qar": 0.0437, "usd": 0.012}, "usd": {"qar": 3.64}, "eur": {"qar": 3.95}}


@pytest.fixture
def fake_rates(monkeypatch):
    """Answers like the real site, and remembers which addresses were asked."""
    calls: list[str] = []

    def download(url: str) -> dict:
        calls.append(url)
        base = url.rsplit("/", 1)[1].removesuffix(".json")
        return {"date": "2026-12-10", base: RATES[base]}

    monkeypatch.setattr(rate_service, "_download", download)
    return calls


def paid_abroad(client, amount=1000, currency="INR", day="2026-12-10", **extra):
    response = client.post("/api/expenses", json={
        "amount": 1, "category": "Food", "description": "Dosa in Kochi", "spent_on": day,
        "original_amount": amount, "original_currency": currency, **extra})
    return response


# ---------- Converting ----------
def test_amount_is_converted_with_the_rate_of_that_day(client, fake_rates):
    response = paid_abroad(client)
    assert response.status_code == 201, response.text
    expense = response.json()
    assert (expense["amount"], expense["original_amount"], expense["original_currency"],
            expense["exchange_rate"]) == (43.7, 1000, "INR", 0.0437)
    assert fake_rates == [
        "https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@2026-12-10/v1/currencies/inr.json"]


def test_reports_use_the_converted_amount(client, fake_rates):
    paid_abroad(client, 1000)
    paid_abroad(client, 50, "USD")
    summary = client.get("/api/summary", params={"month": "2026-12"}).json()
    assert summary["total"] == round(43.7 + 182.0, 2)


def test_each_day_is_downloaded_only_once(client, fake_rates):
    paid_abroad(client, 1000)
    paid_abroad(client, 500)
    paid_abroad(client, 200, day="2026-12-11")
    assert len(fake_rates) == 2                          # 10 Dec once, 11 Dec once


def test_your_own_rate_is_used_without_downloading(client, fake_rates):
    expense = paid_abroad(client, 1000, exchange_rate=0.045).json()
    assert (expense["amount"], expense["exchange_rate"]) == (45.0, 0.045)
    assert fake_rates == []


def test_paid_in_your_own_currency_is_a_normal_expense(client, fake_rates):
    expense = paid_abroad(client, 80, "QAR").json()
    assert (expense["amount"], expense["original_currency"], expense["exchange_rate"]) == (
        80, None, None)
    assert fake_rates == []


def test_a_normal_expense_is_unchanged(client):
    response = client.post("/api/expenses", json={
        "amount": 12.5, "category": "Food", "description": "Karak", "spent_on": "2026-12-10"})
    expense = response.json()
    assert (expense["amount"], expense["original_amount"], expense["original_currency"]) == (
        12.5, None, None)


def test_editing_recalculates_and_can_go_back_to_your_currency(client, fake_rates):
    expense = paid_abroad(client, 1000).json()
    data = {"amount": 1, "category": "Food", "description": "Dosa", "spent_on": "2026-12-10",
            "original_amount": 2000, "original_currency": "INR"}
    updated = client.put(f"/api/expenses/{expense['id']}", json=data).json()
    assert updated["amount"] == 87.4
    plain = {"amount": 90, "category": "Food", "description": "Dosa", "spent_on": "2026-12-10"}
    back = client.put(f"/api/expenses/{expense['id']}", json=plain).json()
    assert (back["amount"], back["original_currency"], back["exchange_rate"]) == (90, None, None)


def test_your_home_currency_is_used(client, fake_rates):
    client.patch("/api/auth/me", json={"currency": "USD"})
    expense = paid_abroad(client, 1000).json()
    assert (expense["amount"], expense["exchange_rate"]) == (12.0, 0.012)


@pytest.mark.parametrize("extra", [
    {"original_amount": 100},                     # no currency
    {"original_currency": "INR"},                 # no amount
    {"original_currency": "XYZ", "original_amount": 5},
    {"original_currency": "INR", "original_amount": -5},
    {"original_currency": "INR", "original_amount": 5, "exchange_rate": 0},
])
def test_bad_input_is_refused(client, extra):
    response = client.post("/api/expenses", json={
        "amount": 1, "category": "Food", "description": "x", "spent_on": "2026-12-10", **extra})
    assert response.status_code == 422


# ---------- When the rate site is down ----------
def test_the_second_address_is_tried(client, monkeypatch):
    calls = []

    def download(url):
        calls.append(url)
        if "jsdelivr" in url:
            raise OSError("down")
        return {"inr": {"qar": 0.044}}

    monkeypatch.setattr(rate_service, "_download", download)
    assert paid_abroad(client).json()["amount"] == 44.0
    assert "currency-api.pages.dev" in calls[1]


def test_without_any_rate_the_user_is_asked_to_type_it(client, monkeypatch):
    def download(url):
        raise OSError("no internet")

    monkeypatch.setattr(rate_service, "_download", download)
    response = paid_abroad(client)
    assert response.status_code == 503 and "Type the rate yourself" in response.json()["detail"]
    assert paid_abroad(client, exchange_rate=0.0437).status_code == 201   # typed: fine
    assert client.get("/api/expenses").json()[0]["amount"] == 43.7


def test_a_currency_the_site_does_not_have(client, monkeypatch):
    monkeypatch.setattr(rate_service, "_download", lambda url: {"inr": {"usd": 0.012}})
    assert paid_abroad(client).status_code == 503


def test_today_asks_for_todays_file_then_latest(client, monkeypatch):
    calls = []

    def download(url):
        calls.append(url)
        if "latest" not in url:
            raise OSError("today's file is not published yet")
        return {"inr": {"qar": 0.0437}}

    monkeypatch.setattr(rate_service, "_download", download)
    today = date.today().isoformat()
    assert paid_abroad(client, day=today).status_code == 201
    assert today in calls[0] and today in calls[1]          # both addresses, dated
    assert "currency-api@latest" in calls[2]


def test_an_old_day_never_uses_latest(client, monkeypatch):
    calls = []

    def download(url):
        calls.append(url)
        raise OSError("down")

    monkeypatch.setattr(rate_service, "_download", download)
    paid_abroad(client, day="2026-01-05")
    assert len(calls) == 2 and not any("latest" in url for url in calls)


# ---------- The rates endpoint ----------
def test_rate_endpoint(client, fake_rates):
    rate = client.get("/api/rates", params={"base": "INR", "day": "2026-12-10"}).json()
    assert rate == {"base": "INR", "quote": "QAR", "day": "2026-12-10", "rate": 0.0437}
    eur = client.get("/api/rates", params={"base": "EUR", "quote": "QAR",
                                           "day": "2026-12-10"}).json()
    assert eur["rate"] == 3.95
    same = client.get("/api/rates", params={"base": "QAR"}).json()
    assert same["rate"] == 1.0


def test_rate_endpoint_needs_login_and_a_known_currency(client, anon_client, fake_rates):
    assert anon_client.get("/api/rates", params={"base": "INR"}).status_code == 401
    assert client.get("/api/rates", params={"base": "XYZ"}).status_code == 422


def test_rate_urls_can_be_configured(monkeypatch):
    assert "{day}" in settings.exchange_rates_urls and "{base}" in settings.exchange_rates_urls
