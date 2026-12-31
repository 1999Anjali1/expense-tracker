"""Tests for the budget endpoints and the budget_status rules."""
import pytest

from app.schemas import BudgetLevel
from app.services.budget_service import budget_status


def test_budget_is_empty_at_first(client):
    assert client.get("/api/budget").json() == {"monthly_amount": None, "carry_over": False}


def test_set_and_change_budget(client):
    assert client.put("/api/budget", json={"monthly_amount": 2500}).json()["monthly_amount"] == 2500
    client.put("/api/budget", json={"monthly_amount": 3000})
    assert client.get("/api/budget").json() == {"monthly_amount": 3000, "carry_over": False}


def test_invalid_budget_is_rejected(client):
    assert client.put("/api/budget", json={"monthly_amount": 0}).status_code == 422
    assert client.put("/api/budget", json={"monthly_amount": -50}).status_code == 422


@pytest.mark.parametrize(
    ("spent", "budget", "level"),
    [
        (500, 1000, BudgetLevel.OK),
        (800, 1000, BudgetLevel.WARNING),
        (1000, 1000, BudgetLevel.WARNING),
        (1001, 1000, BudgetLevel.OVER_BUDGET),
        (500, None, BudgetLevel.NO_BUDGET),
    ],
)
def test_budget_status_levels(spent, budget, level):
    assert budget_status(spent, budget).level == level


def test_budget_status_numbers():
    status = budget_status(850, 1000)
    assert (status.percent, status.remaining) == (85.0, 150)
