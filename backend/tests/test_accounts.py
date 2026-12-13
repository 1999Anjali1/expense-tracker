"""Tests for accounts (wallets): balances, transfers, and linking expenses/income to them."""
import pytest

from tests.conftest import PASSWORD


def new_account(client, name="QNB current", kind="Bank", opening=1000):
    response = client.post("/api/accounts", json={"name": name, "kind": kind,
                                                  "opening_balance": opening})
    assert response.status_code == 201, response.text
    return response.json()


def spend(client, amount, account_id, category="Food"):
    data = {"amount": amount, "category": category, "description": "x",
            "spent_on": "2026-12-05", "account_id": account_id}
    response = client.post("/api/expenses", json=data)
    assert response.status_code == 201, response.text
    return response.json()


def receive(client, amount, account_id):
    data = {"amount": amount, "source": "Salary", "received_on": "2026-12-01",
            "account_id": account_id}
    assert client.post("/api/income", json=data).status_code == 201


def overview(client):
    return client.get("/api/accounts").json()


def balance_of(client, account_id):
    return next(a for a in overview(client)["accounts"] if a["id"] == account_id)


# ---------- Balances ----------
def test_new_account(client):
    account = new_account(client)
    assert (account["balance"], account["money_in"], account["money_out"]) == (1000, 0, 0)
    assert (account["kind"], account["transactions"]) == ("Bank", 0)


def test_balance_counts_income_expenses_and_transfers(client):
    bank = new_account(client, opening=1000)
    cash = new_account(client, "Cash wallet", "Cash", opening=50)
    receive(client, 5000, bank["id"])
    spend(client, 120.5, bank["id"])
    spend(client, 30, cash["id"])
    spend(client, 999, None)                                   # no account: not counted
    transfer = {"from_account_id": bank["id"], "to_account_id": cash["id"], "amount": 300,
                "note": " ATM "}
    created = client.post("/api/transfers", json=transfer).json()
    assert created["note"] == "ATM"

    b, c = balance_of(client, bank["id"]), balance_of(client, cash["id"])
    assert (b["money_in"], b["money_out"], b["balance"]) == (5000, 420.5, 5579.5)
    assert (c["money_in"], c["money_out"], c["balance"]) == (300, 30, 320)
    assert (b["transactions"], c["transactions"]) == (3, 2)
    assert overview(client)["net_worth"] == 5899.5


def test_credit_card_can_go_negative(client):
    card = new_account(client, "Visa card", "Credit card", opening=0)
    spend(client, 250, card["id"], "Shopping")
    assert balance_of(client, card["id"])["balance"] == -250


def test_transfers_are_not_spending(client):
    bank, cash = new_account(client), new_account(client, "Cash", "Cash", 0)
    client.post("/api/transfers", json={"from_account_id": bank["id"],
                                        "to_account_id": cash["id"], "amount": 300,
                                        "made_on": "2026-12-05"})
    summary = client.get("/api/summary", params={"month": "2026-12"}).json()
    assert summary["total"] == 0


# ---------- Linking ----------
def test_expense_keeps_its_account_and_can_be_filtered(client):
    bank, cash = new_account(client), new_account(client, "Cash", "Cash", 0)
    spend(client, 10, bank["id"])
    spend(client, 20, cash["id"])
    page = client.get("/api/expenses/search", params={"account_id": cash["id"]}).json()
    assert [(e["amount"], e["account_id"]) for e in page["items"]] == [(20, cash["id"])]


def test_recurring_expenses_are_paid_from_their_account(client):
    bank = new_account(client)
    data = {"amount": 3000, "category": "Bills", "description": "Rent",
            "spent_on": "2026-11-01", "account_id": bank["id"]}
    item = client.post("/api/recurring", json=data).json()
    assert item["account_id"] == bank["id"]
    assert all(e["account_id"] == bank["id"] for e in client.get("/api/expenses").json())


def test_import_into_an_account(client):
    cash = new_account(client, "Cash", "Cash", 0)
    items = [{"spent_on": "2026-12-01", "amount": 5, "description": "Karak",
              "category": "Food", "account_id": cash["id"]}]
    assert client.post("/api/import/commit", json={"items": items}).status_code == 201
    assert balance_of(client, cash["id"])["balance"] == -5


@pytest.mark.parametrize("path", ["/api/expenses", "/api/income", "/api/recurring"])
def test_cannot_use_someone_elses_account(client, login_as, path):
    theirs = new_account(login_as("other@example.com"))
    data = {"/api/expenses": {"amount": 5, "category": "Food", "description": "x"},
            "/api/income": {"amount": 5, "source": "Salary"},
            "/api/recurring": {"amount": 5, "category": "Food", "description": "x"}}[path]
    response = client.post(path, json={**data, "account_id": theirs["id"]})
    assert response.status_code == 422
    assert response.json()["detail"] == "This account does not exist"


# ---------- Editing and deleting ----------
def test_rename_and_change_opening_balance(client):
    account = new_account(client)
    edited = client.put(f"/api/accounts/{account['id']}",
                        json={"name": " Main bank ", "kind": "Bank", "opening_balance": 2500})
    assert (edited.json()["name"], edited.json()["balance"]) == ("Main bank", 2500)


def test_deleting_an_account_keeps_expenses(client):
    bank, cash = new_account(client), new_account(client, "Cash", "Cash", 0)
    expense = spend(client, 10, bank["id"])
    client.post("/api/transfers", json={"from_account_id": bank["id"],
                                        "to_account_id": cash["id"], "amount": 5})
    assert client.delete(f"/api/accounts/{bank['id']}").status_code == 204
    assert client.get(f"/api/expenses/{expense['id']}").json()["account_id"] is None
    assert client.get("/api/transfers").json() == []
    assert balance_of(client, cash["id"])["balance"] == 0


def test_transfer_rules(client, login_as):
    bank = new_account(client)
    theirs = new_account(login_as("other@example.com"))
    same = client.post("/api/transfers", json={"from_account_id": bank["id"],
                                               "to_account_id": bank["id"], "amount": 5})
    assert same.status_code == 400 and same.json()["detail"] == "Choose two different accounts"
    foreign = client.post("/api/transfers", json={"from_account_id": bank["id"],
                                                  "to_account_id": theirs["id"], "amount": 5})
    assert foreign.status_code == 422
    zero = client.post("/api/transfers", json={"from_account_id": bank["id"],
                                               "to_account_id": theirs["id"], "amount": 0})
    assert zero.status_code == 422


def test_list_and_delete_transfers(client):
    bank, cash, card = (new_account(client), new_account(client, "Cash", "Cash", 0),
                        new_account(client, "Card", "Credit card", 0))
    first = client.post("/api/transfers", json={"from_account_id": bank["id"],
                                                "to_account_id": cash["id"], "amount": 5}).json()
    client.post("/api/transfers", json={"from_account_id": bank["id"],
                                        "to_account_id": card["id"], "amount": 7})
    assert len(client.get("/api/transfers").json()) == 2
    only_cash = client.get("/api/transfers", params={"account_id": cash["id"]}).json()
    assert [t["amount"] for t in only_cash] == [5]
    assert client.delete(f"/api/transfers/{first['id']}").status_code == 204
    assert client.delete(f"/api/transfers/{first['id']}").status_code == 404


@pytest.mark.parametrize("bad", [{"name": "  "}, {"kind": "Piggy bank"}, {"name": "x" * 41}])
def test_invalid_account(client, bad):
    data = {"name": "Bank", "kind": "Bank", "opening_balance": 0, **bad}
    assert client.post("/api/accounts", json=data).status_code == 422


def test_accounts_belong_to_one_user(client, login_as):
    account = new_account(client)
    other = login_as("other@example.com")
    assert other.get("/api/accounts").json() == {"accounts": [], "net_worth": 0}
    assert other.delete(f"/api/accounts/{account['id']}").status_code == 404


def test_deleting_the_user_removes_accounts(client):
    bank, cash = new_account(client), new_account(client, "Cash", "Cash", 0)
    spend(client, 10, bank["id"])
    client.post("/api/transfers", json={"from_account_id": bank["id"],
                                        "to_account_id": cash["id"], "amount": 5})
    assert client.request("DELETE", "/api/auth/me",
                          json={"password": PASSWORD}).status_code == 204


def test_requires_login(anon_client):
    assert anon_client.get("/api/accounts").status_code == 401
    assert anon_client.get("/api/transfers").status_code == 401
