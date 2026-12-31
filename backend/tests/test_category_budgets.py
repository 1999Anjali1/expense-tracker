"""Tests for /api/category-budgets: limits per category and how much is used each month."""
import pytest

from app.schemas import BudgetLevel


def add(client, amount, category, spent_on):
    data = {"amount": amount, "category": category, "description": "x", "spent_on": spent_on}
    assert client.post("/api/expenses", json=data).status_code == 201


def row_for(client, category, month="2026-12"):
    rows = client.get("/api/category-budgets", params={"month": month}).json()
    return next(row for row in rows if row["category"] == category)


def test_every_category_is_listed_even_without_a_limit(client):
    rows = client.get("/api/category-budgets", params={"month": "2026-12"}).json()
    assert [row["category"] for row in rows] == [
        "Food", "Transport", "Bills", "Shopping", "Health", "Other"]
    assert all(row["level"] == "NO_BUDGET" and row["budget"] is None for row in rows)


def test_set_limit_then_see_spending_and_level(client):
    add(client, 300, "Food", "2026-12-03")
    add(client, 150, "Food", "2026-12-10")
    add(client, 999, "Food", "2026-11-30")          # another month: not counted

    response = client.put("/api/category-budgets/Food", json={"monthly_amount": 800})
    assert response.json() == {"category": "Food", "monthly_amount": 800, "carry_over": False}

    food = row_for(client, "Food")
    assert (food["budget"], food["spent"], food["remaining"]) == (800, 450, 350)
    assert (food["percent"], food["level"]) == (56.2, "OK")


@pytest.mark.parametrize(
    ("spent", "level"),
    [(700, BudgetLevel.WARNING), (800, BudgetLevel.WARNING), (900, BudgetLevel.OVER_BUDGET)],
)
def test_levels_per_category(client, spent, level):
    client.put("/api/category-budgets/Bills", json={"monthly_amount": 800})
    add(client, spent, "Bills", "2026-12-05")
    assert row_for(client, "Bills")["level"] == level


def test_changing_a_limit_replaces_it(client):
    client.put("/api/category-budgets/Health", json={"monthly_amount": 200})
    client.put("/api/category-budgets/Health", json={"monthly_amount": 350})
    assert row_for(client, "Health")["budget"] == 350


def test_delete_limit(client):
    client.put("/api/category-budgets/Shopping", json={"monthly_amount": 400})
    assert client.delete("/api/category-budgets/Shopping").status_code == 204
    assert row_for(client, "Shopping")["budget"] is None
    assert client.delete("/api/category-budgets/Shopping").status_code == 404


def test_invalid_input_is_rejected(client):
    assert client.put("/api/category-budgets/Food", json={"monthly_amount": 0}).status_code == 422
    assert client.put("/api/category-budgets/Gifts", json={"monthly_amount": 10}).status_code == 422
    assert client.get("/api/category-budgets", params={"month": "2026-13"}).status_code == 422


def test_limits_belong_to_one_user(client, login_as):
    client.put("/api/category-budgets/Food", json={"monthly_amount": 800})
    other = login_as("other@example.com")
    assert row_for(other, "Food")["budget"] is None
    assert other.delete("/api/category-budgets/Food").status_code == 404
    assert row_for(client, "Food")["budget"] == 800


def test_requires_login(anon_client):
    assert anon_client.get("/api/category-budgets").status_code == 401
