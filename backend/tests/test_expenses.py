"""Tests for the /api/expenses endpoints."""
from datetime import date

from fastapi.testclient import TestClient

LUNCH = {"amount": 45.5, "category": "Food", "description": "Lunch", "spent_on": "2026-12-05"}


def create(client: TestClient, **changes) -> dict:
    response = client.post("/api/expenses", json={**LUNCH, **changes})
    assert response.status_code == 201
    return response.json()


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok", "version": "dev"}


def test_create_and_read_expense(client):
    created = create(client)
    assert created["id"] == 1
    assert created["amount"] == 45.5
    assert client.get("/api/expenses/1").json() == created


def test_date_defaults_to_today(client):
    data = {"amount": 10, "category": "Other", "description": "Coffee"}
    response = client.post("/api/expenses", json=data)
    assert response.json()["spent_on"] == date.today().isoformat()


def test_list_filters_by_category_and_month(client):
    create(client)
    create(client, category="Bills", description="Internet")
    create(client, spent_on="2026-11-20", description="Old lunch")
    food_dec = client.get("/api/expenses", params={"category": "Food", "month": "2026-12"}).json()
    assert [e["description"] for e in food_dec] == ["Lunch"]


def test_invalid_input_is_rejected(client):
    bad_inputs = [
        {**LUNCH, "amount": -5},
        {**LUNCH, "amount": 0},
        {**LUNCH, "description": "   "},
        {**LUNCH, "category": "Cars"},
        {**LUNCH, "spent_on": "2026-13-01"},
    ]
    for data in bad_inputs:
        assert client.post("/api/expenses", json=data).status_code == 422, data


def test_invalid_month_filter_is_rejected(client):
    for month in ["January", "2026-13", "2026-1"]:
        assert client.get("/api/expenses", params={"month": month}).status_code == 422


def test_update_expense(client):
    create(client)
    changes = {**LUNCH, "amount": 60, "description": "Big lunch"}
    response = client.put("/api/expenses/1", json=changes)
    assert response.status_code == 200
    assert response.json()["amount"] == 60
    assert client.get("/api/expenses/1").json()["description"] == "Big lunch"


def test_missing_expense_gives_404(client):
    assert client.get("/api/expenses/99").status_code == 404
    assert client.put("/api/expenses/99", json=LUNCH).status_code == 404
    assert client.delete("/api/expenses/99").status_code == 404


def test_delete_expense(client):
    create(client)
    assert client.delete("/api/expenses/1").status_code == 204
    assert client.get("/api/expenses/1").status_code == 404
