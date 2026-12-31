"""The demo users: a full year of data that is renewed every day."""
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app import jobs
from app.models import Expense, Household, SmsMessage, User
from app.schemas import BudgetIn
from app.seed import DEMO_EMAIL, DEMO_PASSWORD, PARTNER_EMAIL, refresh_demo, seed
from app.services import budget_service, subscription_service, user_service


def spent_in(db, user_id, start, end):
    return db.scalar(select(func.sum(Expense.amount)).where(
        Expense.user_id == user_id, Expense.spent_on >= start, Expense.spent_on < end)) or 0


# The first day of a year, a leap day, the end of a long month and an ordinary day
@pytest.mark.parametrize("today", [date(2027, 1, 1), date(2028, 2, 29), date(2026, 12, 31),
                                   date(2027, 5, 14)])
def test_the_demo_looks_right_on_any_day(db_session, today):
    seed(db_session, today)
    user = user_service.get_user_by_email(db_session, DEMO_EMAIL)
    assert user_service.authenticate(db_session, DEMO_EMAIL, DEMO_PASSWORD) == user

    newest = db_session.scalar(select(func.max(Expense.spent_on)).where(
        Expense.user_id == user.id))
    assert today - timedelta(days=1) <= newest <= today          # nothing in the future
    last_month_end = today.replace(day=1)
    last_month_start = (last_month_end - timedelta(days=1)).replace(day=1)
    assert 1000 < spent_in(db_session, user.id, last_month_start, last_month_end) < 3500
    assert budget_service.get_budget(db_session, user.id).monthly_amount == 2500

    found = subscription_service.find(db_session, user.id, today)
    assert [s.description for s in found] == ["Ooredoo Fiber", "Spotify Premium"]
    statuses = db_session.scalars(select(SmsMessage.status).where(
        SmsMessage.user_id == user.id).order_by(SmsMessage.id)).all()
    assert statuses == ["added", "added", "check"]


def test_renewed_once_a_day_and_only_the_demo(db_session, client):
    client.post("/api/expenses", json={"amount": 10, "category": "Food", "description": "Mine"})
    today = datetime.now(UTC).date()
    seed(db_session, today)
    demo = user_service.get_user_by_email(db_session, DEMO_EMAIL)
    budget_service.set_budget(db_session, demo.id, BudgetIn(monthly_amount=9))  # a visitor plays
    assert not refresh_demo(db_session, today)                          # made today: nothing to do
    assert refresh_demo(db_session, today + timedelta(days=1))          # the next day

    emails = db_session.scalars(select(User.email).order_by(User.email)).all()
    assert emails == ["anjali@example.com", DEMO_EMAIL, PARTNER_EMAIL]
    demo = user_service.get_user_by_email(db_session, DEMO_EMAIL)
    assert budget_service.get_budget(db_session, demo.id).monthly_amount == 2500
    assert db_session.scalar(select(func.count(Household.id))) == 1     # the old one is gone
    assert [e["description"] for e in client.get("/api/expenses").json()] == ["Mine"]


def test_without_demo_users_nothing_is_added(db_session):
    assert not refresh_demo(db_session, date(2027, 1, 1))
    assert db_session.scalar(select(func.count(User.id))) == 0


def test_a_problem_with_the_demo_does_not_stop_the_server(monkeypatch, caplog):
    def boom(*_):
        raise RuntimeError("database down")
    monkeypatch.setattr(jobs, "refresh_demo", boom)
    jobs.renew_demo()
    assert "could not be renewed" in caplog.text
