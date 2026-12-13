"""Tests for savings goals: progress, monthly amount needed, add/withdraw money."""
from datetime import date, timedelta

import pytest

from app.models import SavingsGoal
from app.schemas import GoalStatus
from app.services.goal_service import months_left, progress

TODAY = date(2026, 12, 13)


# ---------- Pure rules ----------
@pytest.mark.parametrize(
    ("target", "expected"),
    [
        (date(2027, 6, 13), 6),      # exactly six months
        (date(2027, 6, 1), 5),       # a little less than six
        (date(2026, 12, 20), 1),     # later this month still counts as 1
        (date(2026, 12, 13), 1),     # today
        (date(2026, 12, 12), 0),     # yesterday: the date has passed
        (date(2027, 12, 13), 12),
    ],
)
def test_months_left(target, expected):
    assert months_left(TODAY, target) == expected


def goal(target=5000, when=None):
    return SavingsGoal(id=1, name="Trip", target_amount=target, target_date=when)


def test_progress_with_a_date():
    result = progress(goal(5000, date(2027, 6, 13)), 1200, TODAY)
    assert (result.saved, result.remaining, result.percent) == (1200, 3800, 24.0)
    assert (result.months_left, result.monthly_needed) == (6, 633.33)
    assert result.status == GoalStatus.ON_TRACK


def test_progress_without_a_date():
    result = progress(goal(10000, None), 3000, TODAY)
    assert result.months_left is None and result.monthly_needed is None
    assert result.status == GoalStatus.ON_TRACK


def test_achieved_goal_caps_at_100_percent():
    result = progress(goal(1000, date(2027, 1, 1)), 1250, TODAY)
    assert (result.percent, result.remaining, result.status) == (100, 0, GoalStatus.ACHIEVED)
    assert result.monthly_needed is None


def test_overdue_goal():
    result = progress(goal(1000, date(2026, 11, 30)), 400, TODAY)
    assert result.status == GoalStatus.OVERDUE and result.months_left == 0


# ---------- Endpoints ----------
def create(client, **data):
    body = {"name": "Trip to India", "target_amount": 5000, **data}
    response = client.post("/api/goals", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_create_with_starting_amount(client):
    goal = create(client, starting_amount=800)
    assert (goal["saved"], goal["percent"], goal["status"]) == (800, 16.0, "ON_TRACK")
    history = client.get(f"/api/goals/{goal['id']}/contributions").json()
    assert [row["amount"] for row in history] == [800]


def test_add_and_withdraw_money(client):
    goal = create(client)
    url = f"/api/goals/{goal['id']}/contributions"
    assert client.post(url, json={"amount": 1000}).json()["saved"] == 1000
    assert client.post(url, json={"amount": -250}).json()["saved"] == 750
    too_much = client.post(url, json={"amount": -800})
    assert too_much.status_code == 400
    assert "more than you have saved" in too_much.json()["detail"]
    assert client.post(url, json={"amount": 0}).status_code == 422
    assert len(client.get(url).json()) == 2


def test_reaching_the_target(client):
    goal = create(client, target_amount=500, starting_amount=200)
    done = client.post(f"/api/goals/{goal['id']}/contributions", json={"amount": 300}).json()
    assert (done["status"], done["percent"]) == ("ACHIEVED", 100)


def test_monthly_needed_uses_the_date(client):
    when = (date.today() + timedelta(days=400)).isoformat()
    goal = create(client, target_amount=1200, target_date=when)
    assert goal["months_left"] >= 12 and goal["monthly_needed"] <= 100


def test_list_orders_dated_goals_first(client):
    create(client, name="No date")
    create(client, name="Later", target_date="2099-01-01")
    create(client, name="Sooner", target_date="2098-01-01")
    names = [g["name"] for g in client.get("/api/goals").json()]
    assert names == ["Sooner", "Later", "No date"]


def test_edit_and_delete(client):
    goal = create(client, starting_amount=100)
    edited = client.put(f"/api/goals/{goal['id']}",
                        json={"name": " New car ", "target_amount": 20000}).json()
    assert (edited["name"], edited["target_amount"], edited["saved"]) == ("New car", 20000, 100)
    assert client.delete(f"/api/goals/{goal['id']}").status_code == 204
    assert client.get("/api/goals").json() == []
    assert client.get(f"/api/goals/{goal['id']}/contributions").status_code == 404


@pytest.mark.parametrize("bad", [{"name": "  "}, {"target_amount": 0},
                                 {"starting_amount": -5}, {"name": "x" * 61}])
def test_invalid_input(client, bad):
    body = {"name": "Trip", "target_amount": 5000, **bad}
    assert client.post("/api/goals", json=body).status_code == 422


def test_goals_belong_to_one_user(client, login_as):
    goal = create(client)
    other = login_as("other@example.com")
    assert other.get("/api/goals").json() == []
    url = f"/api/goals/{goal['id']}"
    assert other.put(url, json={"name": "x", "target_amount": 1}).status_code == 404
    assert other.post(f"{url}/contributions", json={"amount": 5}).status_code == 404
    assert other.delete(url).status_code == 404


def test_deleting_the_account_removes_goals(client, login_as):
    create(client, starting_amount=100)
    from tests.conftest import PASSWORD
    assert client.request("DELETE", "/api/auth/me", json={"password": PASSWORD}).status_code == 204


def test_requires_login(anon_client):
    assert anon_client.get("/api/goals").status_code == 401
