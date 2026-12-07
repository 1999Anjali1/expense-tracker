"""Tests for GET /api/reports/trend (spending per month, for charts)."""
from datetime import date

from app.services.summary_service import last_months


def add(client, amount, spent_on):
    data = {"amount": amount, "category": "Food", "description": "x", "spent_on": spent_on}
    assert client.post("/api/expenses", json=data).status_code == 201


def test_last_months_crosses_the_year():
    assert last_months("2026-02", 4) == ["2025-11", "2025-12", "2026-01", "2026-02"]


def test_trend_has_every_month_including_empty_ones(client):
    add(client, 100, "2026-12-05")
    add(client, 50, "2026-12-20")
    add(client, 30, "2026-10-01")
    add(client, 999, "2025-01-01")          # too old: not in the last 12 months

    trend = client.get("/api/reports/trend", params={"end": "2026-12"}).json()

    assert len(trend) == 12
    assert trend[0] == {"month": "2026-01", "total": 0, "income": 0}
    assert trend[-1] == {"month": "2026-12", "total": 150, "income": 0}
    assert {"month": "2026-10", "total": 30, "income": 0} in trend
    assert {"month": "2026-11", "total": 0, "income": 0} in trend


def test_trend_length_and_default_end_month(client):
    trend = client.get("/api/reports/trend", params={"months": 3}).json()
    assert len(trend) == 3
    assert trend[-1]["month"] == date.today().strftime("%Y-%m")


def test_trend_validation(client):
    for params in [{"months": 0}, {"months": 25}, {"end": "2026-13"}]:
        assert client.get("/api/reports/trend", params=params).status_code == 422, params


def test_trend_is_per_user(client, login_as):
    add(client, 100, date.today().isoformat())
    other = login_as("ravi@example.com")
    assert all(item["total"] == 0 for item in other.get("/api/reports/trend").json())


def test_trend_needs_login(anon_client):
    assert anon_client.get("/api/reports/trend").status_code == 401
