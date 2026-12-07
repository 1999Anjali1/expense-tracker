"""Tests for /api/income and the savings numbers in /api/summary."""
SALARY = {"amount": 4500, "source": "Salary", "description": "December salary",
          "received_on": "2026-12-01"}


def test_sources_are_public(anon_client):
    assert anon_client.get("/api/income/sources").json() == [
        "Salary", "Freelance", "Business", "Investment", "Gift", "Other"]


def test_create_read_update_delete(client):
    created = client.post("/api/income", json=SALARY)
    assert created.status_code == 201
    income_id = created.json()["id"]
    assert client.get(f"/api/income/{income_id}").json()["amount"] == 4500

    changed = client.put(f"/api/income/{income_id}", json={**SALARY, "amount": 4800})
    assert changed.json()["amount"] == 4800

    assert client.delete(f"/api/income/{income_id}").status_code == 204
    assert client.get(f"/api/income/{income_id}").status_code == 404


def test_description_is_optional_and_date_defaults_to_today(client):
    response = client.post("/api/income", json={"amount": 100, "source": "Gift"})
    assert response.status_code == 201
    assert response.json()["description"] == ""


def test_list_by_month_newest_first(client):
    client.post("/api/income", json=SALARY)
    client.post("/api/income", json={**SALARY, "received_on": "2026-12-20", "source": "Freelance"})
    client.post("/api/income", json={**SALARY, "received_on": "2026-11-01"})
    december = client.get("/api/income", params={"month": "2026-12"}).json()
    assert [item["received_on"] for item in december] == ["2026-12-20", "2026-12-01"]


def test_invalid_income_is_rejected(client):
    for data in [{**SALARY, "amount": 0}, {**SALARY, "source": "Lottery"},
                 {**SALARY, "description": "x" * 101}]:
        assert client.post("/api/income", json=data).status_code == 422, data


def test_income_is_private(client, login_as):
    income_id = client.post("/api/income", json=SALARY).json()["id"]
    other = login_as("ravi@example.com")
    assert other.get("/api/income").json() == []
    assert other.get(f"/api/income/{income_id}").status_code == 404
    assert other.delete(f"/api/income/{income_id}").status_code == 404


def test_summary_shows_savings(client):
    client.post("/api/income", json=SALARY)
    client.post("/api/expenses", json={"amount": 1500, "category": "Bills",
                                       "description": "Rent", "spent_on": "2026-12-02"})
    summary = client.get("/api/summary", params={"month": "2026-12"}).json()
    assert (summary["income"], summary["total"], summary["savings"]) == (4500, 1500, 3000)
    assert summary["savings_rate"] == 66.7


def test_summary_without_income(client):
    client.post("/api/expenses", json={"amount": 50, "category": "Food",
                                       "description": "Lunch", "spent_on": "2026-12-02"})
    summary = client.get("/api/summary", params={"month": "2026-12"}).json()
    assert (summary["income"], summary["savings"], summary["savings_rate"]) == (0, -50, None)


def test_trend_includes_income(client):
    client.post("/api/income", json=SALARY)
    trend = client.get("/api/reports/trend", params={"end": "2026-12", "months": 2}).json()
    assert trend == [{"month": "2026-11", "total": 0, "income": 0},
                     {"month": "2026-12", "total": 0, "income": 4500}]
