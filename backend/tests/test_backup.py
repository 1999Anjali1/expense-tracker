"""Tests for the full backup: export everything, and restore it (replacing the data)."""
import io
import json

import pytest

from tests.conftest import PASSWORD

BACKUP = "/api/backup"


def make_data(client):
    """A bit of everything, with links between them (account, category, tags, goal...)."""
    client.patch("/api/auth/me", json={"currency": "QAR"})
    client.post("/api/categories/mine", json={"name": "Kids school", "color": "#aa3366",
                                              "icon": "🎒"})
    bank = client.post("/api/accounts", json={"name": "QNB", "kind": "Bank",
                                              "opening_balance": 5000}).json()
    cash = client.post("/api/accounts", json={"name": "Wallet", "kind": "Cash"}).json()
    client.post("/api/transfers", json={"from_account_id": bank["id"], "to_account_id": cash["id"],
                                        "amount": 300, "made_on": "2026-12-01"})
    client.post("/api/expenses", json={"amount": 900, "category": "Kids school",
                                       "description": "Fees", "spent_on": "2026-12-02",
                                       "account_id": bank["id"], "tags": ["school", "term-2"]})
    client.post("/api/expenses", json={"amount": 1, "category": "Food", "description": "Dosa",
                                       "spent_on": "2026-12-03", "original_amount": 1000,
                                       "original_currency": "INR", "exchange_rate": 0.0437})
    client.post("/api/expenses/splits", json={
        "description": "Lulu", "spent_on": "2026-12-04",
        "parts": [{"category": "Food", "amount": 300}, {"category": "Health", "amount": 50}]})
    client.post("/api/income", json={"amount": 9000, "source": "Salary",
                                     "received_on": "2026-12-01", "account_id": bank["id"]})
    client.post("/api/recurring", json={"amount": 4500, "category": "Bills",
                                        "description": "Rent", "spent_on": "2030-01-01"})
    client.put("/api/budget", json={"monthly_amount": 8000})
    client.put("/api/category-budgets/Kids school", json={"monthly_amount": 1000})
    goal = client.post("/api/goals", json={"name": "Trip", "target_amount": 5000,
                                           "starting_amount": 1000}).json()
    client.post(f"/api/goals/{goal['id']}/contributions", json={"amount": 250,
                                                                "made_on": "2026-12-05"})
    client.post("/api/loans", json={"name": "Car", "balance": 40000, "annual_rate": 6.5,
                                    "monthly_payment": 1200})


def snapshot(client) -> dict:
    """What the user sees, without ids (they change on restore)."""
    def strip(items, *drop):
        return [{k: v for k, v in item.items() if k not in ("id", *drop)} for item in items]
    expenses = client.get("/api/expenses").json()
    overview = client.get("/api/accounts").json()        # balances include the transfers
    accounts = overview["accounts"]
    return {
        "expenses": sorted(strip(expenses, "account_id", "split_id"),
                           key=lambda e: (e["spent_on"], e["amount"])),
        "split_lines": sum(1 for e in expenses if e["split_id"]),
        "income": strip(client.get("/api/income").json(), "account_id"),
        "accounts": sorted(strip(accounts), key=lambda a: a["name"]),
        "net_worth": overview["net_worth"],
        "categories": strip(client.get("/api/categories/mine").json()),
        "recurring": strip(client.get("/api/recurring").json()),
        "budget": client.get("/api/budget").json(),
        "goals": strip(client.get("/api/goals").json()),
        "loans": strip(client.get("/api/loans").json()),
        "tags": client.get("/api/tags").json(),
    }


def restore(client, data, password=PASSWORD):
    body = json.dumps(data).encode() if not isinstance(data, bytes) else data
    return client.post(f"{BACKUP}/restore", data={"password": password},
                       files={"file": ("backup.json", io.BytesIO(body), "application/json")})


# ---------- Export ----------
def test_export_has_everything(client):
    make_data(client)
    response = client.get(BACKUP)
    assert response.status_code == 200
    assert "attachment" in response.headers["content-disposition"]
    assert response.headers["cache-control"] == "private, no-store"
    data = response.json()
    assert (data["format"], data["version"], data["currency"]) == (
        "smart-expense-tracker-backup", 1, "QAR")
    assert len(data["expenses"]) == 4 and len(data["accounts"]) == 2
    fees = next(e for e in data["expenses"] if e["description"] == "Fees")
    assert fees["tags"] == ["school", "term-2"]
    assert fees["account_id"] in {a["id"] for a in data["accounts"]}
    dosa = next(e for e in data["expenses"] if e["description"] == "Dosa")
    assert (dosa["original_currency"], dosa["original_amount"]) == ("INR", 1000)
    assert data["goals"][0]["contributions"][-1]["amount"] == 250
    assert data["monthly_budget"] == 8000 and data["loans"][0]["name"] == "Car"


def test_export_has_no_secrets(client):
    make_data(client)
    text = client.get(BACKUP).text
    for secret in ("password", "hashed", "token", "totp", "@example.com"):
        assert secret not in text.lower()


# ---------- Restore ----------
def test_round_trip_gives_back_the_same_data(client):
    make_data(client)
    before = snapshot(client)
    backup = client.get(BACKUP).json()
    # Change everything, then restore
    for expense in client.get("/api/expenses").json():
        client.delete(f"/api/expenses/{expense['id']}")
    client.post("/api/loans", json={"name": "Extra", "balance": 1, "annual_rate": 1,
                                    "monthly_payment": 1})
    response = restore(client, backup)
    assert response.status_code == 200, response.text
    assert response.json()["expenses"] == 4
    assert snapshot(client) == before


def test_restore_into_another_account(client, login_as):
    make_data(client)
    backup = client.get(BACKUP).json()
    other = login_as("someone@example.com")
    assert restore(other, backup).status_code == 200
    assert len(other.get("/api/expenses").json()) == 4
    assert other.get("/api/tags").json()[0]["name"] in ("school", "term-2")


def test_wrong_password_changes_nothing(client):
    make_data(client)
    backup = client.get(BACKUP).json()
    backup["expenses"] = []
    response = restore(client, backup, password="wrong-password")
    assert response.status_code == 400
    assert len(client.get("/api/expenses").json()) == 4


@pytest.mark.parametrize("change, message", [
    (lambda b: b.update(format="something-else"), "format"),
    (lambda b: b["expenses"][0].update(amount=-5), "amount"),
    (lambda b: b["expenses"][0].update(account_id=999), "Unknown account"),
    (lambda b: b["expenses"][0].update(category="Unicorns"), "Unknown categories"),
    (lambda b: b.update(currency="XYZ"), "currency"),
])
def test_a_bad_file_is_refused_and_nothing_changes(client, change, message):
    make_data(client)
    before = snapshot(client)
    backup = client.get(BACKUP).json()
    change(backup)
    response = restore(client, backup)
    assert response.status_code == 422
    assert message in response.json()["detail"]
    assert snapshot(client) == before


@pytest.mark.parametrize("body, code", [(b"not json at all", 400),
                                        (b"\xff\xfe", 400),
                                        (b"[1, 2, 3]", 422)])
def test_not_a_backup_file(client, body, code):
    assert restore(client, body).status_code == code


def test_too_big(client, monkeypatch):
    from app.routers import backup
    monkeypatch.setattr(backup, "MAX_FILE", 100)
    assert restore(client, b"x" * 200).status_code == 413


def test_receipt_photos_are_counted_as_removed(client):
    import io as _io

    from PIL import Image
    expense = client.post("/api/expenses", json={"amount": 5, "category": "Food",
                                                 "description": "x",
                                                 "spent_on": "2026-12-01"}).json()
    photo = _io.BytesIO()
    Image.new("RGB", (50, 50), "white").save(photo, format="JPEG")
    client.put(f"/api/expenses/{expense['id']}/receipt",
               files={"file": ("r.jpg", photo.getvalue(), "image/jpeg")})
    backup = client.get(BACKUP).json()
    assert restore(client, backup).json()["receipts_removed"] == 1


def test_demo_account_cannot_restore(client, login_as):
    demo = login_as("demo@example.com")
    backup = demo.get(BACKUP).json()
    assert restore(demo, backup).status_code == 403


def test_needs_login(anon_client):
    assert anon_client.get(BACKUP).status_code == 401
