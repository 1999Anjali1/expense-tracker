"""Tests for the month calendar."""
from datetime import date, timedelta

CALENDAR = "/api/reports/calendar"


def spend(client, amount, day, description="x", category="Food"):
    response = client.post("/api/expenses", json={"amount": amount, "category": category,
                                                  "description": description, "spent_on": day})
    assert response.status_code == 201, response.text


def test_every_day_of_the_month_is_there(client):
    days = client.get(CALENDAR, params={"month": "2026-02"}).json()["days"]
    assert len(days) == 28
    assert (days[0]["date"], days[-1]["date"]) == ("2026-02-01", "2026-02-28")
    assert len(client.get(CALENDAR, params={"month": "2028-02"}).json()["days"]) == 29  # leap


def test_spent_and_income_per_day(client):
    spend(client, 30, "2026-11-09")
    spend(client, 53.5, "2026-11-09")
    spend(client, 12, "2026-11-20")
    spend(client, 99, "2026-12-01")                       # next month: not counted
    spend(client, 99, "2026-10-31")                       # month before: not counted
    client.post("/api/income", json={"amount": 9000, "source": "Salary",
                                     "received_on": "2026-11-25"})
    result = client.get(CALENDAR, params={"month": "2026-11"}).json()
    by_date = {d["date"]: d for d in result["days"]}
    assert (by_date["2026-11-09"]["spent"], by_date["2026-11-09"]["expenses"]) == (83.5, 2)
    assert by_date["2026-11-20"]["spent"] == 12
    assert by_date["2026-11-25"]["income"] == 9000
    assert by_date["2026-11-10"] == {"date": "2026-11-10", "spent": 0, "expenses": 0,
                                     "income": 0}
    assert (result["total_spent"], result["total_income"], result["busiest_day"]) == (
        95.5, 9000, 83.5)


def test_bills_still_to_come(client):
    next_month = (date.today().replace(day=1) + timedelta(days=32)).replace(day=1)
    month = next_month.strftime("%Y-%m")
    client.post("/api/recurring", json={"amount": 4500, "category": "Bills",
                                        "description": "Rent",
                                        "spent_on": next_month.replace(day=1).isoformat()})
    client.post("/api/recurring", json={"amount": 45, "category": "Other",
                                        "description": "Netflix",
                                        "spent_on": next_month.replace(day=5).isoformat()})
    result = client.get(CALENDAR, params={"month": month}).json()
    assert [(b["description"], b["date"][-2:]) for b in result["bills"]] == [("Rent", "01"),
                                                                            ("Netflix", "05")]
    assert result["bills_total"] == 4545
    # The month before the first payment shows no bill
    this_month = date.today().strftime("%Y-%m")
    assert client.get(CALENDAR, params={"month": this_month}).json()["bills"] == []


def test_paused_and_already_added_bills_are_not_shown(client):
    start = (date.today().replace(day=1) + timedelta(days=32)).replace(day=1)
    item = client.post("/api/recurring", json={"amount": 30, "category": "Other",
                                               "description": "Gym",
                                               "spent_on": start.isoformat()}).json()
    month = start.strftime("%Y-%m")
    data = {"amount": 30, "category": "Other", "description": "Gym",
            "spent_on": start.isoformat(), "active": False}
    client.put(f"/api/recurring/{item['id']}", json=data)
    assert client.get(CALENDAR, params={"month": month}).json()["bills"] == []
    # A bill that was already added this month is an expense now, not a bill
    past = date.today().replace(day=1)
    client.post("/api/recurring", json={"amount": 70, "category": "Bills",
                                        "description": "Water", "spent_on": past.isoformat()})
    now = client.get(CALENDAR, params={"month": past.strftime("%Y-%m")}).json()
    assert now["bills"] == []
    assert next(d for d in now["days"] if d["date"] == past.isoformat())["spent"] == 70


def test_default_is_this_month_and_bad_months_are_refused(client):
    assert client.get(CALENDAR).json()["month"] == date.today().strftime("%Y-%m")
    assert client.get(CALENDAR, params={"month": "2026-13"}).status_code == 422


def test_calendar_is_private(client, login_as):
    spend(client, 30, "2026-11-09")
    other = login_as("someone@example.com")
    assert other.get(CALENDAR, params={"month": "2026-11"}).json()["total_spent"] == 0
