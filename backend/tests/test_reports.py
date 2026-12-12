"""Tests for the Reports page endpoints: year view, month comparison and CSV export."""
import csv
import io

import pytest

from app.services.report_service import percent_change, safe_cell


def add(client, amount, category, spent_on, description="x"):
    data = {"amount": amount, "category": category, "description": description,
            "spent_on": spent_on}
    assert client.post("/api/expenses", json=data).status_code == 201


def add_income(client, amount, received_on):
    data = {"amount": amount, "source": "Salary", "received_on": received_on}
    assert client.post("/api/income", json=data).status_code == 201


# ---------- Small rules ----------
@pytest.mark.parametrize(("new", "old", "expected"),
                         [(150, 100, 50.0), (50, 100, -50.0), (100, 100, 0.0), (80, 0, None)])
def test_percent_change(new, old, expected):
    assert percent_change(new, old) == expected


@pytest.mark.parametrize(("text", "expected"),
                         [("Lunch", "Lunch"), ("=1+2", "'=1+2"), ("@SUM(A1)", "'@SUM(A1)"),
                          ("-5 refund", "'-5 refund"), ("+call", "'+call")])
def test_safe_cell_blocks_formulas(text, expected):
    assert safe_cell(text) == expected


# ---------- Year ----------
def test_year_report(client):
    add(client, 100, "Food", "2026-01-15")
    add(client, 300, "Bills", "2026-03-01")
    add(client, 50, "Food", "2026-03-20")
    add(client, 999, "Food", "2025-12-31")                      # another year
    add_income(client, 1000, "2026-03-01")

    report = client.get("/api/reports/year", params={"year": 2026}).json()

    assert [m["month"] for m in report["months"]][:3] == ["2026-01", "2026-02", "2026-03"]
    assert len(report["months"]) == 12
    assert report["months"][1] == {"month": "2026-02", "spent": 0, "income": 0, "savings": 0}
    assert report["months"][2] == {"month": "2026-03", "spent": 350, "income": 1000,
                                   "savings": 650}
    assert (report["total_spent"], report["total_income"]) == (450, 1000)
    assert (report["total_savings"], report["savings_rate"]) == (550, 55.0)
    assert report["by_category"] == [
        {"category": "Bills", "total": 300, "percent": 66.7},
        {"category": "Food", "total": 150, "percent": 33.3},
    ]


def test_empty_year(client):
    report = client.get("/api/reports/year", params={"year": 2030}).json()
    assert report["total_spent"] == 0 and report["savings_rate"] is None
    assert report["by_category"] == []


def test_year_is_validated(client):
    assert client.get("/api/reports/year", params={"year": 1500}).status_code == 422


# ---------- Compare ----------
def test_compare_months(client):
    add(client, 200, "Food", "2026-11-10")
    add(client, 300, "Food", "2026-12-10")
    add(client, 150, "Bills", "2026-11-05")                     # nothing in December
    add(client, 80, "Health", "2026-12-02")                     # nothing in November

    result = client.get("/api/reports/compare", params={"month": "2026-12"}).json()

    assert (result["month"], result["previous_month"]) == ("2026-12", "2026-11")
    assert (result["total_this_month"], result["total_last_month"]) == (380, 350)
    assert (result["change"], result["change_percent"]) == (30, 8.6)
    rows = {row["category"]: row for row in result["categories"]}
    assert len(rows) == 6
    assert rows["Food"]["change_percent"] == 50.0
    assert rows["Bills"]["change_percent"] == -100.0
    assert rows["Health"]["change_percent"] is None             # new this month
    assert result["categories"][0]["category"] == "Bills"         # biggest change first (-150)


def test_compare_across_new_year(client):
    result = client.get("/api/reports/compare", params={"month": "2027-01"}).json()
    assert result["previous_month"] == "2026-12"


# ---------- CSV ----------
def read_csv(response):
    return list(csv.reader(io.StringIO(response.text.lstrip("﻿"))))


def test_export_csv(client):
    add(client, 12.5, "Food", "2026-12-01", "Karak, tea")       # a comma inside the text
    add(client, 300, "Bills", "2026-12-31", "=HYPERLINK(evil)")
    add(client, 99, "Food", "2027-01-01", "outside the range")

    response = client.get("/api/reports/expenses.csv",
                          params={"date_from": "2026-12-01", "date_to": "2026-12-31"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/csv")
    assert 'filename="expenses_2026-12-01_to_2026-12-31.csv"' in \
        response.headers["content-disposition"]
    assert read_csv(response) == [
        ["Date", "Category", "Description", "Amount (QAR)"],
        ["2026-12-01", "Food", "Karak, tea", "12.50"],
        ["2026-12-31", "Bills", "'=HYPERLINK(evil)", "300.00"],
    ]


def test_export_only_own_expenses(client, login_as):
    add(client, 10, "Food", "2026-12-01")
    other = login_as("other@example.com")
    response = other.get("/api/reports/expenses.csv",
                         params={"date_from": "2026-01-01", "date_to": "2026-12-31"})
    assert read_csv(response) == [["Date", "Category", "Description", "Amount (QAR)"]]


def test_export_dates_are_validated(client):
    url = "/api/reports/expenses.csv"
    assert client.get(url, params={"date_from": "2026-12-31",
                                   "date_to": "2026-12-01"}).status_code == 422
    assert client.get(url, params={"date_from": "2010-01-01",
                                   "date_to": "2026-12-01"}).status_code == 422
    assert client.get(url).status_code == 422


@pytest.mark.parametrize("path", ["/api/reports/year", "/api/reports/compare",
                                  "/api/reports/expenses.csv?date_from=2026-01-01&date_to=2026-01-02"])
def test_requires_login(anon_client, path):
    assert anon_client.get(path).status_code == 401
