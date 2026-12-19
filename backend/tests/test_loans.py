"""Tests for the loan / debt planner: the maths, and the endpoints."""
from datetime import date

import pytest

from app.services.loan_planner import LoanInput, never_paid_off, simulate

LOANS = "/api/loans"


# ---------- The maths ----------
def test_matches_the_textbook_formula():
    # 10,000 at 12% a year (1% a month), 888.49 a month: paid off in exactly 12 months,
    # about 661.88 interest (the standard loan formula)
    result = simulate([LoanInput(1, "x", 10000, 12, 888.49)])
    assert result.months == 12
    assert result.total_interest == pytest.approx(661.88, abs=0.05)
    assert result.balances[-1] == 0


def test_zero_interest_is_just_a_division():
    result = simulate([LoanInput(1, "Family loan", 1200, 0, 100)])
    assert (result.months, result.total_interest, result.total_paid) == (12, 0, 1200)


def test_a_payment_below_the_interest_never_ends():
    loan = LoanInput(1, "Card", 10000, 24, 150)        # interest alone is 200 a month
    assert never_paid_off(loan)
    assert simulate([loan]).months is None
    assert not never_paid_off(LoanInput(1, "Card", 10000, 24, 250))


def test_last_payment_is_only_what_is_left():
    result = simulate([LoanInput(1, "x", 250, 0, 100)])
    assert (result.months, result.total_paid) == (3, 250)      # 100 + 100 + 50


def test_avalanche_pays_the_highest_rate_first():
    loans = [LoanInput(1, "Car", 5000, 5, 200), LoanInput(2, "Card", 6000, 24, 200)]
    result = simulate(loans, extra=300, strategy="avalanche")
    assert result.order == [2, 1]                       # the card (24%) first


def test_snowball_pays_the_smallest_balance_first():
    loans = [LoanInput(1, "Car", 5000, 5, 200), LoanInput(2, "Card", 6000, 24, 200)]
    result = simulate(loans, extra=300, strategy="snowball")
    assert result.order == [1, 2]                       # the car (smaller) first


def test_extra_money_saves_interest_and_time_and_avalanche_saves_most():
    loans = [LoanInput(1, "Car", 40000, 6.5, 1200), LoanInput(2, "Card", 8000, 24, 400),
             LoanInput(3, "Personal", 15000, 9, 600)]
    minimum = simulate(loans)
    avalanche = simulate(loans, 500, "avalanche")
    snowball = simulate(loans, 500, "snowball")
    assert avalanche.months < minimum.months
    assert avalanche.total_interest < minimum.total_interest
    assert avalanche.total_interest <= snowball.total_interest


def test_a_paid_off_loans_payment_rolls_over():
    # Without the roll-over the car would take 25 months; with the card's 500 added
    # after the card is paid, it is much sooner
    loans = [LoanInput(1, "Car", 5000, 0, 200), LoanInput(2, "Card", 1000, 0, 500)]
    rolled = simulate(loans, extra=0.01, strategy="avalanche")
    assert rolled.payoff_month[2] == 2
    assert rolled.payoff_month[1] < 25


# ---------- The endpoints ----------
def add(client, name="Car loan", balance=40000, rate=6.5, payment=1200):
    response = client.post(LOANS, json={"name": name, "balance": balance,
                                        "annual_rate": rate, "monthly_payment": payment})
    assert response.status_code == 201, response.text
    return response.json()


def test_add_and_list_loans(client):
    loan = add(client)
    assert (loan["name"], loan["covers_interest"]) == ("Car loan", True)
    assert 30 < loan["payoff_months"] < 40
    assert [item["id"] for item in client.get(LOANS).json()] == [loan["id"]]


def test_a_loan_that_never_ends_is_flagged(client):
    loan = add(client, "Credit card", 10000, 24, 150)
    assert (loan["covers_interest"], loan["payoff_months"]) == (False, None)
    plan = client.get(f"{LOANS}/plan").json()
    assert plan["strategies"][0]["months"] is None
    assert plan["strategies"][0]["debt_free_on"] is None


def test_update_and_delete(client):
    loan = add(client)
    data = {"name": "Car loan", "balance": 30000, "annual_rate": 6.5, "monthly_payment": 1200}
    assert client.put(f"{LOANS}/{loan['id']}", json=data).json()["balance"] == 30000
    assert client.delete(f"{LOANS}/{loan['id']}").status_code == 204
    assert client.get(LOANS).json() == []


@pytest.mark.parametrize("body", [
    {"name": "", "balance": 100, "annual_rate": 5, "monthly_payment": 10},
    {"name": "x", "balance": 0, "annual_rate": 5, "monthly_payment": 10},
    {"name": "x", "balance": 100, "annual_rate": -1, "monthly_payment": 10},
    {"name": "x", "balance": 100, "annual_rate": 101, "monthly_payment": 10},
    {"name": "x", "balance": 100, "annual_rate": 5, "monthly_payment": 0},
])
def test_bad_loans_are_refused(client, body):
    assert client.post(LOANS, json=body).status_code == 422


def test_plan_compares_three_ways(client):
    add(client, "Car loan", 40000, 6.5, 1200)
    add(client, "Credit card", 8000, 24, 400)
    plan = client.get(f"{LOANS}/plan", params={"extra": 500}).json()
    assert (plan["extra"], plan["total_owed"], plan["monthly_total"]) == (500, 48000, 2100)
    minimum, avalanche, snowball = plan["strategies"]
    assert [s["strategy"] for s in plan["strategies"]] == ["minimum", "avalanche", "snowball"]
    assert (minimum["interest_saved"], minimum["months_saved"]) == (0, 0)
    assert avalanche["interest_saved"] > 0 and avalanche["months_saved"] > 0
    assert avalanche["order"] == ["Credit card", "Car loan"]
    assert plan["recommended"] == "avalanche"
    assert len(avalanche["balances"]) == avalanche["months"]
    first = date.fromisoformat(avalanche["debt_free_on"])
    assert first.day == 1 and first > date.today()


def test_without_extra_money_the_minimum_plan_is_shown(client):
    add(client)
    assert client.get(f"{LOANS}/plan").json()["recommended"] == "minimum"


def test_plan_without_loans(client):
    plan = client.get(f"{LOANS}/plan").json()
    assert plan["total_owed"] == 0
    assert plan["strategies"][0]["months"] is None


def test_loans_are_private(client, login_as):
    loan = add(client)
    other = login_as("someone@example.com")
    assert other.get(LOANS).json() == []
    assert other.get(f"{LOANS}/plan").json()["total_owed"] == 0
    data = {"name": "x", "balance": 1, "annual_rate": 1, "monthly_payment": 1}
    assert other.put(f"{LOANS}/{loan['id']}", json=data).status_code == 404
    assert other.delete(f"{LOANS}/{loan['id']}").status_code == 404


def test_at_most_20_loans(client):
    for number in range(20):
        add(client, f"Loan {number}", 100, 1, 10)
    response = client.post(LOANS, json={"name": "One more", "balance": 100, "annual_rate": 1,
                                        "monthly_payment": 10})
    assert response.status_code == 409
