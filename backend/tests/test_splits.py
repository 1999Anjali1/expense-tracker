"""Tests for one receipt split across categories."""
import pytest

SPLITS = "/api/expenses/splits"

LULU = {
    "description": "Lulu weekly shop",
    "spent_on": "2026-12-05",
    "tags": ["#Weekly Shop"],
    "parts": [
        {"category": "Food", "amount": 300},
        {"category": "Shopping", "amount": 150.257},
        {"category": "Health", "amount": 50},
    ],
}


def split(client, data=None):
    response = client.post(SPLITS, json=data or LULU)
    assert response.status_code == 201, response.text
    return response.json()


# ---------- Creating ----------
def test_split_creates_one_expense_per_category(client):
    receipt = split(client)
    assert len(receipt["split_id"]) == 32
    assert receipt["total"] == 500.26          # 150.257 is rounded to 150.26
    assert [(p["category"], p["amount"]) for p in receipt["parts"]] == [
        ("Food", 300), ("Shopping", 150.26), ("Health", 50)]
    for part in receipt["parts"]:
        assert part["description"] == "Lulu weekly shop"
        assert part["tags"] == ["weekly-shop"]
        assert part["split_id"] == receipt["split_id"]
    assert len(client.get("/api/expenses").json()) == 3


def test_reports_and_budgets_count_each_part_in_its_category(client):
    split(client)
    summary = client.get("/api/summary", params={"month": "2026-12"}).json()
    totals = {c["category"]: c["total"] for c in summary["by_category"]}
    assert totals == {"Food": 300, "Shopping": 150.26, "Health": 50}
    client.put("/api/category-budgets/Food", json={"monthly_amount": 400})
    budgets = client.get("/api/category-budgets", params={"month": "2026-12"}).json()
    assert next(b for b in budgets if b["category"] == "Food")["spent"] == 300
    assert client.get("/api/tags").json() == [{"name": "weekly-shop", "count": 3,
                                                "total": 500.26}]


def test_normal_expenses_have_no_split_id(client):
    response = client.post("/api/expenses", json={
        "amount": 5, "category": "Food", "description": "x", "spent_on": "2026-12-05"})
    assert response.json()["split_id"] is None


@pytest.mark.parametrize("parts", [
    [{"category": "Food", "amount": 300}],                                    # only one part
    [{"category": "Food", "amount": 300}, {"category": "Food", "amount": 5}],  # same category
    [{"category": "Food", "amount": 300}, {"category": "Shopping", "amount": 0}],
    [{"category": f"C{n}", "amount": 1} for n in range(11)],                  # too many
])
def test_bad_splits_are_refused(client, parts):
    assert client.post(SPLITS, json={**LULU, "parts": parts}).status_code == 422


def test_unknown_category_or_account_is_refused(client, login_as):
    parts = [{"category": "Food", "amount": 1}, {"category": "Unicorns", "amount": 1}]
    assert client.post(SPLITS, json={**LULU, "parts": parts}).status_code == 422
    other = login_as("someone@example.com")
    account = other.post("/api/accounts", json={"name": "Theirs", "kind": "Bank"}).json()
    assert client.post(SPLITS, json={**LULU, "account_id": account["id"]}).status_code == 422


def test_custom_categories_can_be_used(client):
    client.post("/api/categories/mine", json={"name": "Kids school"})
    receipt = split(client, {**LULU, "parts": [{"category": "Food", "amount": 10},
                                               {"category": "Kids school", "amount": 90}]})
    assert receipt["total"] == 100


# ---------- Reading, changing, deleting ----------
def test_read_a_split(client):
    receipt = split(client)
    assert client.get(f"{SPLITS}/{receipt['split_id']}").json() == receipt


def test_replace_the_parts(client):
    receipt = split(client)
    new = {**LULU, "description": "Lulu", "tags": [],
           "parts": [{"category": "Food", "amount": 320}, {"category": "Bills", "amount": 80}]}
    response = client.put(f"{SPLITS}/{receipt['split_id']}", json=new)
    assert response.status_code == 200, response.text
    updated = response.json()
    assert updated["split_id"] == receipt["split_id"]
    assert updated["total"] == 400
    assert [p["category"] for p in updated["parts"]] == ["Food", "Bills"]
    expenses = client.get("/api/expenses").json()
    assert sorted(e["category"] for e in expenses) == ["Bills", "Food"]
    assert client.get("/api/tags").json() == []          # the unused tag went away


def test_delete_the_whole_receipt(client):
    receipt = split(client)
    client.post("/api/expenses", json={"amount": 5, "category": "Food", "description": "Other",
                                       "spent_on": "2026-12-05"})
    assert client.delete(f"{SPLITS}/{receipt['split_id']}").status_code == 204
    assert [e["description"] for e in client.get("/api/expenses").json()] == ["Other"]
    assert client.get(f"{SPLITS}/{receipt['split_id']}").status_code == 404


def test_one_part_can_still_be_edited_on_its_own(client):
    receipt = split(client)
    part = receipt["parts"][0]
    data = {"amount": 280, "category": "Food", "description": "Lulu weekly shop",
            "spent_on": "2026-12-05", "tags": []}
    updated = client.put(f"/api/expenses/{part['id']}", json=data).json()
    assert updated["split_id"] == receipt["split_id"]          # still part of the receipt
    assert client.get(f"{SPLITS}/{receipt['split_id']}").json()["total"] == 480.26


def test_splits_are_private(client, login_as):
    receipt = split(client)
    other = login_as("someone@example.com")
    url = f"{SPLITS}/{receipt['split_id']}"
    assert other.get(url).status_code == 404
    assert other.put(url, json=LULU).status_code == 404
    assert other.delete(url).status_code == 404
    assert len(client.get("/api/expenses").json()) == 3


def test_bad_split_id_is_refused(client):
    assert client.get(f"{SPLITS}/not-an-id").status_code == 422
