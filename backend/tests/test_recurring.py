"""Tests for recurring expenses: the date rules, the job, and the /api/recurring endpoints."""
from datetime import date, timedelta

import pytest

from app.schemas import RecurringCreate
from app.services import recurring_service
from app.services.recurring_service import create_due_expenses, due_date, next_month

RENT = {"amount": 3000, "category": "Bills", "description": "Rent"}


# ---------- Date rules (pure functions) ----------
@pytest.mark.parametrize(
    ("current", "day", "expected"),
    [
        (date(2026, 1, 15), 15, date(2026, 2, 15)),
        (date(2026, 12, 5), 5, date(2027, 1, 5)),      # into the next year
        (date(2026, 1, 31), 31, date(2026, 2, 28)),    # short month: last day
        (date(2026, 2, 28), 31, date(2026, 3, 31)),    # back to the 31st afterwards
        (date(2028, 1, 31), 31, date(2028, 2, 29)),    # leap year
    ],
)
def test_next_month(current, day, expected):
    assert next_month(current, day) == expected


def test_due_date_clamps_to_month_end():
    assert due_date(2026, 4, 31) == date(2026, 4, 30)


# ---------- The job (service level, with a fixed "today") ----------
def make_item(db_client_user, spent_on):
    db, user_id = db_client_user
    return recurring_service.create_recurring(
        db, user_id, RecurringCreate(**RENT, spent_on=spent_on))


@pytest.fixture
def db_and_user(client):
    """A database session and the id of the logged-in test user."""
    from app.database import get_db
    from app.main import app

    user_id = client.get("/api/auth/me").json()["id"]
    db = next(app.dependency_overrides[get_db]())
    yield db, user_id
    db.close()


def test_job_catches_up_missed_months_once(db_and_user, client):
    db, user_id = db_and_user
    make_item(db_and_user, date(2026, 9, 1))
    assert create_due_expenses(db, date(2026, 12, 12)) == 4       # Sep, Oct, Nov, Dec
    assert create_due_expenses(db, date(2026, 12, 12)) == 0       # running again adds nothing
    dates = [e["spent_on"] for e in client.get("/api/expenses").json()]
    assert sorted(dates) == ["2026-09-01", "2026-10-01", "2026-11-01", "2026-12-01"]
    assert client.get("/api/recurring").json()[0]["next_due"] == "2027-01-01"


def test_job_skips_future_and_paused_items(db_and_user):
    db, _ = db_and_user
    future = make_item(db_and_user, date(2027, 3, 1))
    paused = make_item(db_and_user, date(2026, 1, 1))
    paused.active = False
    db.commit()
    assert create_due_expenses(db, date(2026, 12, 12)) == 0
    assert future.next_due == date(2027, 3, 1)


def test_job_only_touches_the_given_user(db_and_user, login_as):
    db, user_id = db_and_user
    other = login_as("other@example.com")
    other.post("/api/recurring", json={**RENT, "spent_on": "2099-01-01"})
    make_item(db_and_user, date(2026, 11, 1))
    assert create_due_expenses(db, date(2026, 12, 12), user_id) == 2


# ---------- Endpoints ----------
def test_create_in_the_past_adds_expenses_up_to_today(client):
    start = (date.today().replace(day=1) - timedelta(days=1)).replace(day=1)  # 1st of last month
    response = client.post("/api/recurring", json={**RENT, "spent_on": start.isoformat()})
    assert response.status_code == 201
    item = response.json()
    assert item["day_of_month"] == start.day and item["active"] is True
    assert date.fromisoformat(item["next_due"]) > date.today()
    assert len(client.get("/api/expenses").json()) == 2           # last month + this month


def test_create_in_the_future_adds_nothing_yet(client):
    client.post("/api/recurring", json={**RENT, "spent_on": "2099-05-10"})
    assert client.get("/api/expenses").json() == []
    assert client.get("/api/recurring").json()[0]["next_due"] == "2099-05-10"


def test_update_pause_and_resume_without_back_filling(client):
    item = client.post("/api/recurring", json={**RENT, "spent_on": "2099-05-10"}).json()
    url = f"/api/recurring/{item['id']}"

    paused = client.put(url, json={**RENT, "amount": 3200, "spent_on": "2099-05-10",
                                   "active": False}).json()
    assert (paused["amount"], paused["active"]) == (3200, False)

    resumed = client.put(url, json={**RENT, "amount": 3200, "spent_on": "2099-05-10",
                                    "active": True}).json()
    assert resumed["active"] is True and resumed["next_due"] == "2099-05-10"


def test_resume_skips_the_paused_months(client, db_and_user):
    db, _ = db_and_user
    item = client.post("/api/recurring", json={**RENT, "spent_on": "2099-01-01"}).json()
    row = recurring_service.get_recurring(db, db_and_user[1], item["id"])
    row.active, row.next_due = False, date(2020, 1, 1)             # paused for years
    db.commit()
    resumed = client.put(f"/api/recurring/{item['id']}",
                         json={**RENT, "spent_on": "2020-01-01", "active": True}).json()
    next_due = date.fromisoformat(resumed["next_due"])
    assert next_due >= date.today() and next_due.day == 1            # the next 1st from today
    assert len(client.get("/api/expenses").json()) == (1 if next_due == date.today() else 0)


def test_delete_keeps_created_expenses(client):
    item = client.post("/api/recurring", json={**RENT, "spent_on": date.today().isoformat()})
    assert client.delete(f"/api/recurring/{item.json()['id']}").status_code == 204
    assert client.get("/api/recurring").json() == []
    assert len(client.get("/api/expenses").json()) == 1


def test_run_now(client):
    assert client.post("/api/recurring/run").json() == {"created": 0}


def test_invalid_input_is_rejected(client):
    for data in [{**RENT, "amount": 0}, {**RENT, "category": "Rent"},
                 {**RENT, "description": "  "}]:
        assert client.post("/api/recurring", json=data).status_code == 422


def test_other_users_items_are_hidden(client, login_as):
    item = client.post("/api/recurring", json={**RENT, "spent_on": "2099-01-01"}).json()
    other = login_as("other@example.com")
    assert other.get("/api/recurring").json() == []
    assert other.delete(f"/api/recurring/{item['id']}").status_code == 404


def test_requires_login(anon_client):
    assert anon_client.get("/api/recurring").status_code == 401
