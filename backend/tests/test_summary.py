"""Tests for /api/summary and /api/categories."""


def add(client, amount, category, spent_on, description="x"):
    data = {"amount": amount, "category": category, "description": description,
            "spent_on": spent_on}
    assert client.post("/api/expenses", json=data).status_code == 201


def test_categories(client):
    assert client.get("/api/categories").json() == [
        "Food", "Transport", "Bills", "Shopping", "Health", "Other"]


def test_summary_for_a_month(client):
    add(client, 100, "Food", "2026-12-01")
    add(client, 50, "Food", "2026-12-10")
    add(client, 300, "Bills", "2026-12-05", "Rent")
    add(client, 999, "Bills", "2026-11-30", "Old")        # different month
    client.put("/api/budget", json={"monthly_amount": 500})

    summary = client.get("/api/summary", params={"month": "2026-12"}).json()

    assert summary["total"] == 450
    assert summary["by_category"] == [
        {"category": "Bills", "total": 300, "percent": 66.7},
        {"category": "Food", "total": 150, "percent": 33.3},
    ]
    assert summary["monthly_totals"] == [
        {"month": "2026-11", "total": 999},
        {"month": "2026-12", "total": 450},
    ]
    assert [e["description"] for e in summary["top_expenses"]] == ["Old", "Rent", "x"]
    assert summary["budget"]["level"] == "WARNING"
    assert summary["budget"]["percent"] == 90.0


def test_summary_of_empty_month(client):
    summary = client.get("/api/summary", params={"month": "2020-01"}).json()
    assert summary["total"] == 0
    assert summary["by_category"] == []
    assert summary["budget"]["level"] == "NO_BUDGET"


def test_summary_rejects_bad_month(client):
    assert client.get("/api/summary", params={"month": "2026-13"}).status_code == 422
