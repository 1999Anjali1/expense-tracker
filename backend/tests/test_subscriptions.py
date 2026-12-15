"""Tests for the subscription finder (repeating payments -> recurring expenses)."""
from datetime import date, timedelta

import pytest

from app.services.recurring_service import due_date
from app.services.subscription_service import (
    _amount_steady,
    _is_monthly,
    clean_name,
    normalise,
)

SUGGESTIONS = "/api/recurring/suggestions"
TODAY = date.today()


# Tests must not depend on the real calendar: the last payment is always 10 days ago,
# and the others are whole months before it.
LAST = TODAY - timedelta(days=10)


def months_before(when: date, n: int) -> date:
    """The same day n months earlier (day 31 becomes the month's last day)."""
    year, month = when.year, when.month - n
    while month < 1:
        year, month = year - 1, month + 12
    return due_date(year, month, when.day)


def pay(client, description, amount, when, category="Bills"):
    response = client.post("/api/expenses", json={
        "amount": amount, "category": category, "description": description,
        "spent_on": when.isoformat()})
    assert response.status_code == 201, response.text


def monthly(client, description, amount, months=4, category="Bills", last=LAST):
    """Pay something every month, `months` times, the last one on `last`."""
    for n in range(months - 1, -1, -1):
        when = months_before(last, n)
        pay(client, f"{description} {when:%b %Y}", amount, when, category)


def suggestions(client):
    return client.get(SUGGESTIONS).json()


# ---------- The rules ----------
@pytest.mark.parametrize("text, expected", [
    ("Netflix - Dec 2026 #4471", "netflix"),
    ("Ooredoo bill Nov", "ooredoo bill"),
    ("OOREDOO BILL 12/2026", "ooredoo bill"),
    ("Fitness First gym", "fitness first gym"),
    ("2026-12-01", ""),
])
def test_normalise(text, expected):
    assert normalise(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("Ooredoo Fiber Dec", "Ooredoo Fiber"),
    ("Netflix - Dec 2026 #4471", "Netflix"),
    ("Mother's pocket money NOV", "Mother's pocket money"),
    ("2026-12", "2026-12"),                          # nothing left: keep it as it was
])
def test_clean_name(text, expected):
    assert clean_name(text) == expected


@pytest.mark.parametrize("dates, expected", [
    ([date(2026, 9, 5), date(2026, 10, 5), date(2026, 11, 5)], True),
    ([date(2026, 9, 28), date(2026, 10, 30), date(2026, 12, 1)], True),     # a bit early/late
    ([date(2026, 7, 5), date(2026, 8, 5), date(2026, 10, 5), date(2026, 11, 5)], True),  # 1 missed
    ([date(2026, 10, 5), date(2026, 11, 5)], False),                            # only twice
    ([date(2026, 11, 1), date(2026, 11, 8), date(2026, 11, 15)], False),        # weekly
    ([date(2026, 6, 5), date(2026, 8, 5), date(2026, 10, 5)], False),           # every 2 months
    ([date(2026, 1, 5), date(2026, 2, 5), date(2026, 3, 5), date(2026, 9, 5)], False),  # big gap
])
def test_is_monthly(dates, expected):
    assert _is_monthly(dates) == expected


def test_amounts_can_vary_a_little():
    assert _amount_steady([1200, 1150, 1310])           # an electricity bill
    assert not _amount_steady([50, 50, 400])            # not the same payment


# ---------- The endpoint ----------
def test_finds_a_monthly_subscription(client):
    monthly(client, "Fitness First gym", 250, months=4, category="Health")
    pay(client, "Lulu groceries", 85, LAST, "Food")
    [found] = suggestions(client)
    assert found["description"] == "Fitness First gym"           # without the month
    assert (found["category"], found["amount"], found["times"]) == ("Health", 250, 4)
    assert (found["amount_varies"], found["yearly_cost"]) == (False, 3000)
    assert found["last_date"] == LAST.isoformat()
    assert found["first_date"] == months_before(LAST, 3).isoformat()
    assert date.fromisoformat(found["next_due"]) > TODAY


def test_a_bill_that_varies_is_found_and_marked(client):
    for n, amount in ((2, 1200), (1, 1150), (0, 1310)):
        pay(client, "Kahramaa electricity", amount, months_before(LAST, n))
    [found] = suggestions(client)
    assert (found["amount"], found["amount_varies"]) == (1200, True)


def test_weekly_shopping_and_one_offs_are_not_subscriptions(client):
    for days in (7, 14, 21, 28, 35, 42):
        pay(client, "Lulu groceries", 85, TODAY - timedelta(days=days), "Food")
    pay(client, "New phone", 2500, LAST, "Shopping")
    assert suggestions(client) == []


def test_stopped_subscriptions_are_not_suggested(client):
    for n in (8, 7, 6):                                  # last paid 6 months ago
        pay(client, "Old magazine", 30, months_before(LAST, n))
    assert suggestions(client) == []


def test_already_recurring_is_not_suggested(client):
    monthly(client, "Netflix", 45)
    client.post("/api/recurring", json={"amount": 45, "category": "Bills",
                                        "description": "Netflix Jan",
                                        "spent_on": (TODAY + timedelta(days=20)).isoformat()})
    assert suggestions(client) == []


def test_biggest_first(client):
    monthly(client, "Spotify", 19.99)
    monthly(client, "Ooredoo fiber", 230, last=LAST - timedelta(days=3))
    assert [s["amount"] for s in suggestions(client)] == [230, 19.99]


def test_accept_creates_a_recurring_expense_from_the_next_payment(client):
    monthly(client, "Fitness First gym", 250, category="Health")
    [found] = suggestions(client)
    response = client.post(f"{SUGGESTIONS}/{found['key']}/accept")
    assert response.status_code == 201, response.text
    item = response.json()
    assert (item["amount"], item["category"], item["description"]) == (250, "Health",
                                                                       "Fitness First gym")
    assert item["day_of_month"] == found["day_of_month"]
    assert item["next_due"] == found["next_due"]
    assert suggestions(client) == []                      # now it is recurring
    assert len(client.get("/api/expenses").json()) == 4   # nothing was added twice


def test_dismiss_stops_the_suggestion(client):
    monthly(client, "Mother's pocket money", 500, category="Other")
    [found] = suggestions(client)
    assert client.post(f"{SUGGESTIONS}/{found['key']}/dismiss").status_code == 204
    assert client.post(f"{SUGGESTIONS}/{found['key']}/dismiss").status_code == 204  # twice: ok
    assert suggestions(client) == []
    assert client.post(f"{SUGGESTIONS}/{found['key']}/accept").status_code == 404


def test_suggestions_are_private(client, login_as):
    monthly(client, "Fitness First gym", 250)
    [found] = suggestions(client)
    other = login_as("someone@example.com")
    assert suggestions(other) == []
    assert other.post(f"{SUGGESTIONS}/{found['key']}/accept").status_code == 404
    other.post(f"{SUGGESTIONS}/{found['key']}/dismiss")     # only hides it for "other"
    assert len(suggestions(client)) == 1


def test_bad_key_is_refused(client):
    assert client.post(f"{SUGGESTIONS}/not-a-key/accept").status_code == 422


def test_recurring_list_still_works(client):
    assert client.get("/api/recurring").status_code == 200
