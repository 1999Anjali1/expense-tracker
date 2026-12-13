"""Tests for importing a bank statement CSV: column guessing, amounts, dates, categories."""
import json

import pytest

from app.models import Category
from app.schemas import AmountSign, CategorySource
from app.services.import_service import merchant_key, parse_amount, suggest_category

# Layout 1: separate Debit / Credit columns, day-first dates (common in Qatar and India)
DEBIT_CREDIT = """Transaction Date,Description,Debit,Credit,Balance
02/12/2026,POS PURCHASE LULU HYPERMARKET DOHA,"1,250.50",,10000.00
03/12/2026,SALARY DECEMBER,,15000.00,25000.00
05/12/2026,KARWA TAXI 4411,45.00,,24955.00
13/12/2026,Some shop we do not know,99.99,,24855.01
"""

# Layout 2: one Amount column, spending is negative, ; separator, ISO dates, BOM
SIGNED = "﻿Date;Details;Amount (QAR)\n2026-12-01;Talabat order;-85.00\n" \
         "2026-12-02;Refund;20.00\n2026-12-03;OOREDOO BILL;-200.00\n"

# Layout 3: one Amount column where spending is POSITIVE
POSITIVE = "Posting Date,Merchant,Amount\n12/01/2026,Amazon,150.00\n12/02/2026,Pharmacy,40.00\n"


def upload(client, text, filename="statement.csv", mapping=None):
    files = {"file": (filename, text.encode(), "text/csv")}
    data = {"mapping": json.dumps(mapping)} if mapping else None
    return client.post("/api/import/preview", files=files, data=data)


# ---------- Small pure rules ----------
@pytest.mark.parametrize(("text", "expected"), [
    ("1,234.50", 1234.5), ("QAR 99", 99.0), ("-45.00", -45.0), ("(45.00)", -45.0),
    ("45.00 DR", -45.0), ("", None), ("-", None),
])
def test_parse_amount(text, expected):
    assert parse_amount(text) == expected


def test_merchant_key_drops_noise():
    assert merchant_key("POS PURCHASE LULU HYPERMARKET DOHA 4411") == "lulu hypermarket"


def test_suggest_category_prefers_what_the_user_did_before():
    learned = {"lulu hypermarket": Category.SHOPPING}
    assert suggest_category("POS LULU HYPERMARKET", learned) == (Category.SHOPPING,
                                                                 CategorySource.LEARNED)
    assert suggest_category("Lulu express", {}) == (Category.FOOD, CategorySource.KEYWORD)
    assert suggest_category("ABC Trading", {}) == (Category.OTHER, CategorySource.DEFAULT)


# ---------- Preview ----------
def test_debit_credit_layout(client):
    result = upload(client, DEBIT_CREDIT).json()
    mapping = result["mapping"]
    assert (mapping["date"], mapping["description"]) == ("Transaction Date", "Description")
    assert (mapping["debit"], mapping["credit"], mapping["amount"]) == ("Debit", "Credit", None)
    assert mapping["date_format"] == "%d/%m/%Y"
    assert result["skipped_income"] == 1                              # the salary
    rows = result["rows"]
    assert [(r["spent_on"], r["amount"], r["category"]) for r in rows] == [
        ("2026-12-02", 1250.5, "Food"), ("2026-12-05", 45.0, "Transport"),
        ("2026-12-13", 99.99, "Other")]
    assert [r["category_source"] for r in rows] == ["keyword", "keyword", "default"]
    assert result["columns"] == ["Transaction Date", "Description", "Debit", "Credit", "Balance"]


def test_signed_amount_layout(client):
    result = upload(client, SIGNED).json()
    assert result["mapping"]["amount"] == "Amount (QAR)"
    assert result["mapping"]["sign"] == AmountSign.NEGATIVE_IS_SPENDING
    assert [(r["description"], r["amount"]) for r in result["rows"]] == [
        ("Talabat order", 85.0), ("OOREDOO BILL", 200.0)]
    assert result["skipped_income"] == 1                              # the refund


def test_positive_spending_layout(client):
    result = upload(client, POSITIVE).json()
    assert result["mapping"]["sign"] == AmountSign.POSITIVE_IS_SPENDING
    assert [r["category"] for r in result["rows"]] == ["Shopping", "Health"]


def test_user_can_change_the_date_format(client):
    guessed = upload(client, POSITIVE).json()
    assert guessed["rows"][0]["spent_on"] == "2026-01-12"            # read as day-first
    mapping = {**guessed["mapping"], "date_format": "%m/%d/%Y"}
    fixed = upload(client, POSITIVE, mapping=mapping).json()
    assert fixed["rows"][0]["spent_on"] == "2026-12-01"              # 1 December


def test_learns_from_past_expenses(client):
    client.post("/api/expenses", json={"amount": 10, "category": "Shopping",
                                       "description": "Lulu Hypermarket", "spent_on": "2026-11-01"})
    rows = upload(client, DEBIT_CREDIT).json()["rows"]
    assert (rows[0]["category"], rows[0]["category_source"]) == ("Shopping", "learned")


def test_flags_duplicates(client):
    client.post("/api/expenses", json={"amount": 45, "category": "Transport",
                                       "description": "KARWA TAXI 4411", "spent_on": "2026-12-05"})
    rows = upload(client, DEBIT_CREDIT).json()["rows"]
    assert [r["duplicate"] for r in rows] == [False, True, False]


def test_bad_rows_are_reported_not_fatal(client):
    text = DEBIT_CREDIT + "not a date,Something,10.00,,0\n"
    result = upload(client, text).json()
    assert len(result["rows"]) == 3
    assert result["errors"] == ["Row 6: could not read the date or amount"]


@pytest.mark.parametrize(("text", "filename", "message"), [
    ("Date,Description,Amount\n", "a.csv", "no transactions"),
    ("Foo,Bar\n1,2\n", "a.csv", "date and description"),
    (DEBIT_CREDIT, "statement.pdf", ".csv file"),
])
def test_unusable_files(client, text, filename, message):
    response = upload(client, text, filename)
    assert response.status_code == 400 and message in response.json()["detail"]


def test_too_big(client):
    big = "Date,Description,Amount\n" + "2026-12-01,x,-1\n" * 80_000
    response = upload(client, big)
    assert response.status_code == 400 and "too big" in response.json()["detail"]


def test_bad_mapping(client):
    mapping = {"date": "Nope", "description": "Description", "debit": "Debit",
               "date_format": "%d/%m/%Y"}
    response = upload(client, DEBIT_CREDIT, mapping=mapping)
    assert response.status_code == 400 and "Nope" in response.json()["detail"]
    assert upload(client, DEBIT_CREDIT, mapping={"date": 1}).status_code == 422


def test_preview_saves_nothing(client):
    upload(client, DEBIT_CREDIT)
    assert client.get("/api/expenses").json() == []


# ---------- Commit ----------
def test_commit_creates_expenses(client):
    rows = upload(client, DEBIT_CREDIT).json()["rows"]
    items = [{k: r[k] for k in ("spent_on", "amount", "description", "category")} for r in rows]
    items[2]["category"] = "Shopping"                              # the user corrected one
    response = client.post("/api/import/commit", json={"items": items})
    assert response.status_code == 201 and response.json() == {"created": 3}
    saved = client.get("/api/expenses").json()
    assert sorted(e["category"] for e in saved) == ["Food", "Shopping", "Transport"]
    # importing the same file again now shows them as duplicates
    assert all(r["duplicate"] for r in upload(client, DEBIT_CREDIT).json()["rows"])


def test_commit_validates_every_row(client):
    bad = {"items": [{"spent_on": "2026-12-01", "amount": -5, "description": "x",
                      "category": "Food"}]}
    assert client.post("/api/import/commit", json=bad).status_code == 422
    assert client.post("/api/import/commit", json={"items": []}).status_code == 422
    assert client.get("/api/expenses").json() == []


def test_requires_login(anon_client):
    assert upload(anon_client, DEBIT_CREDIT).status_code == 401
    assert anon_client.post("/api/import/commit", json={"items": []}).status_code == 401
