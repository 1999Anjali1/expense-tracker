"""Tests for the web API (web.py).  Run:  pytest -v"""
import pytest
from fastapi.testclient import TestClient

import web
from models import Category
from tracker import ExpenseTracker


@pytest.fixture(autouse=True)
def fresh_tracker(tmp_path, monkeypatch):
    """Use a temporary data file and a small fresh tracker for every test."""
    t = ExpenseTracker(monthly_budget=1000)
    t.add(500, Category.BILLS, "Rent share")
    monkeypatch.setattr(web, "tracker", t)
    monkeypatch.setattr(web, "DATA_FILE", str(tmp_path / "test.json"))


client = TestClient(web.app)


def test_dashboard_page_loads():
    res = client.get("/")
    assert res.status_code == 200 and "Smart Expense Tracker" in res.text


def test_add_and_list_expense():
    res = client.post("/api/expenses", json={"amount": 50, "category": "Food", "description": "Lunch"})
    assert res.status_code == 201
    assert res.json()["budget"]["spent"] == 550
    assert len(client.get("/api/expenses").json()) == 2


def test_invalid_input_rejected():
    assert client.post("/api/expenses", json={"amount": -5, "category": "Food", "description": "x"}).status_code == 422
    assert client.post("/api/expenses", json={"amount": 5, "category": "Cars", "description": "x"}).status_code == 422
    assert client.get("/api/summary", params={"month": "January"}).status_code == 422


def test_update_expense():
    res = client.put("/api/expenses/1", json={"amount": 450, "category": "Bills", "description": "Rent"})
    assert res.status_code == 200
    assert res.json()["expense"]["amount"] == 450
    assert client.put("/api/expenses/99", json={"amount": 1, "category": "Food", "description": "x"}).status_code == 404
    assert client.put("/api/expenses/1", json={"amount": -1, "category": "Food", "description": "x"}).status_code == 422


def test_delete_missing_expense_gives_404():
    assert client.delete("/api/expenses/99").status_code == 404


def test_summary_and_budget():
    client.put("/api/budget", json={"monthly_budget": 600})
    budget = client.get("/api/summary").json()["budget"]
    assert budget["status"] == "WARNING" and budget["percent"] == 83.3
