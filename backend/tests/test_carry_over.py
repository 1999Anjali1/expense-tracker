"""Budgets that carry unspent money over to the next month."""
from datetime import date, timedelta

import pytest

from app.models import Budget, CategoryBudget
from app.services import budget_service
from app.services.budget_service import budget_status, carried_into, next_month
from tests.test_backup import restore


def month_back(count: int) -> str:
    day = date.today().replace(day=1)
    for _ in range(count):
        day = (day - timedelta(days=1)).replace(day=1)
    return day.strftime("%Y-%m")


NOW, LAST, BEFORE = month_back(0), month_back(1), month_back(2)


def spend(client, month, amount, category="Food"):
    data = {"amount": amount, "category": category, "description": "x", "spent_on": f"{month}-05"}
    assert client.post("/api/expenses", json=data).status_code == 201


def food(client, month):
    rows = client.get("/api/category-budgets", params={"month": month}).json()
    return next(row for row in rows if row["category"] == "Food")


def total(client, month):
    return client.get("/api/summary", params={"month": month}).json()["budget"]


# ---------- The rule itself ----------
@pytest.mark.parametrize(("month", "carried"), [
    ("2026-09", 0),         # before it was turned on
    ("2026-10", 0),         # the first month starts with nothing
    ("2026-11", 200),       # 800 - 600
    ("2026-12", 50),        # 800 + 200 - 950
    ("2027-01", 0),         # 800 + 50 - 1000 = overspent: carries nothing, takes nothing away
    ("2027-02", 800),       # a month without spending
])
def test_what_each_month_gets(month, carried):
    spent = {"2026-10": 600, "2026-11": 950, "2026-12": 1000}
    assert carried_into(month, 800, "2026-10", 0, spent) == carried


def test_cents_stay_exact():
    spent = {"2026-01": 0.10, "2026-02": 0.20}
    assert carried_into("2026-03", 0.30, "2026-01", 0, spent) == 0.30


def test_next_month():
    assert (next_month("2026-11"), next_month("2026-12")) == ("2026-12", "2027-01")


def test_the_level_uses_the_carried_money_too():
    status = budget_status(900, 800, carried=200, carry_over=True)
    assert (status.budget, status.monthly_amount, status.carried_over) == (1000, 800, 200)
    assert (status.level, status.remaining, status.percent) == ("WARNING", 100, 90)


# ---------- Through the API ----------
def test_off_unless_asked_for(client):
    client.put("/api/category-budgets/Food", json={"monthly_amount": 800})
    spend(client, LAST, 300)
    row = food(client, NOW)
    assert (row["budget"], row["carried_over"], row["carry_over"]) == (800, 0, False)


def test_a_category_carries_only_its_own_money(client):
    client.put("/api/category-budgets/Food",
               json={"monthly_amount": 800, "carry_over": True, "month": LAST})
    spend(client, LAST, 300)
    spend(client, LAST, 400, "Transport")
    spend(client, BEFORE, 700)                       # before it was turned on: not counted
    row = food(client, NOW)
    assert (row["budget"], row["monthly_amount"], row["carried_over"]) == (1300, 800, 500)
    assert food(client, LAST)["budget"] == 800


def test_the_whole_monthly_budget_carries_over(client):
    client.put("/api/budget", json={"monthly_amount": 1000, "carry_over": True, "month": LAST})
    spend(client, LAST, 300)
    spend(client, LAST, 400, "Transport")
    assert client.get("/api/budget").json() == {"monthly_amount": 1000, "carry_over": True}
    status = total(client, NOW)
    assert (status["budget"], status["carried_over"], status["remaining"]) == (1300, 300, 1300)


def test_correcting_an_old_expense_corrects_the_carried_money(client):
    client.put("/api/category-budgets/Food",
               json={"monthly_amount": 800, "carry_over": True, "month": LAST})
    spend(client, LAST, 300)
    expense = client.get("/api/expenses").json()[0]
    client.delete(f"/api/expenses/{expense['id']}")
    assert food(client, NOW)["carried_over"] == 800


def test_a_new_amount_does_not_change_the_past(client):
    client.put("/api/category-budgets/Food",
               json={"monthly_amount": 800, "carry_over": True, "month": LAST})
    spend(client, LAST, 300)
    client.put("/api/category-budgets/Food", json={"monthly_amount": 100, "month": NOW})
    row = food(client, NOW)
    assert (row["budget"], row["carried_over"], row["carry_over"]) == (600, 500, True)


def test_saving_the_same_amount_changes_nothing(client, db_session):
    client.put("/api/category-budgets/Food",
               json={"monthly_amount": 800, "carry_over": True, "month": LAST})
    client.put("/api/category-budgets/Food", json={"monthly_amount": 800, "carry_over": True})
    assert db_session.query(CategoryBudget).one().carry_from == LAST


def test_turning_it_off_and_on_starts_again(client):
    url = "/api/category-budgets/Food"
    client.put(url, json={"monthly_amount": 800, "carry_over": True, "month": LAST})
    client.put(url, json={"monthly_amount": 800, "carry_over": False})
    assert food(client, NOW)["carried_over"] == 0
    client.put(url, json={"monthly_amount": 800, "carry_over": True, "month": NOW})
    assert (food(client, NOW)["carried_over"], food(client, NOW)["carry_over"]) == (0, True)


def test_a_month_to_come_promises_nothing(client):
    client.put("/api/budget", json={"monthly_amount": 1000, "carry_over": True, "month": LAST})
    after = next_month(budget_service.this_month())
    assert total(client, after)["budget"] == 1000


def test_months_are_checked(client):
    for month in ("2026-13", "1026-01", "soon"):
        answer = client.put("/api/budget", json={"monthly_amount": 5, "month": month})
        assert answer.status_code == 422


def test_a_backup_keeps_the_carried_money(client, db_session):
    client.put("/api/budget", json={"monthly_amount": 1000, "carry_over": True, "month": LAST})
    client.put("/api/category-budgets/Food",
               json={"monthly_amount": 800, "carry_over": True, "month": BEFORE})
    spend(client, BEFORE, 300)
    client.put("/api/category-budgets/Food", json={"monthly_amount": 600, "month": LAST})
    before = (food(client, NOW), total(client, NOW))
    assert before[0]["carried_over"] == 1100          # 500 from before, 600 from last month
    backup = client.get("/api/backup").json()
    client.put("/api/category-budgets/Food", json={"monthly_amount": 1, "carry_over": False})
    client.put("/api/budget", json={"monthly_amount": 1, "carry_over": False})
    assert restore(client, backup).status_code == 200
    assert (food(client, NOW), total(client, NOW)) == before
    db_session.expire_all()
    assert db_session.query(Budget).one().carry_from == LAST
