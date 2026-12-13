"""Tests for the Settings page endpoints: currency, change password, delete account."""
from app.schemas import CURRENCIES
from tests.conftest import PASSWORD

NEW_PASSWORD = "brand-new-pass-456"


def login_status(anon_client, email, password):
    return anon_client.post("/api/auth/login",
                            data={"username": email, "password": password}).status_code


# ---------- Currency ----------
def test_new_users_use_qar(client):
    assert client.get("/api/auth/me").json()["currency"] == "QAR"


def test_currencies_are_public(anon_client):
    currencies = anon_client.get("/api/auth/currencies").json()
    assert currencies[0] == "QAR" and "USD" in currencies and list(CURRENCIES) == currencies


def test_change_currency(client):
    assert client.patch("/api/auth/me", json={"currency": "INR"}).json()["currency"] == "INR"
    assert client.get("/api/auth/me").json()["currency"] == "INR"


def test_unknown_currency_is_rejected(client):
    assert client.patch("/api/auth/me", json={"currency": "XYZ"}).status_code == 422


# ---------- Password ----------
def test_change_password(client, anon_client):
    email = client.get("/api/auth/me").json()["email"]
    response = client.put("/api/auth/me/password",
                          json={"current_password": PASSWORD, "new_password": NEW_PASSWORD})
    assert response.status_code == 200
    assert response.json()["access_token"]                          # this device stays logged in
    assert login_status(anon_client, email, PASSWORD) == 401        # the old one stops working
    assert login_status(anon_client, email, NEW_PASSWORD) == 200


def test_wrong_current_password(client):
    data = {"current_password": "not-my-password", "new_password": NEW_PASSWORD}
    response = client.put("/api/auth/me/password", json=data)
    assert response.status_code == 400
    assert response.json()["detail"] == "The current password is wrong"


def test_new_password_rules(client):
    same = client.put("/api/auth/me/password",
                      json={"current_password": PASSWORD, "new_password": PASSWORD})
    assert same.status_code == 400
    short = client.put("/api/auth/me/password",
                       json={"current_password": PASSWORD, "new_password": "short"})
    assert short.status_code == 422


# ---------- Delete account ----------
def fill_with_data(client):
    client.post("/api/expenses", json={"amount": 10, "category": "Food", "description": "x"})
    client.post("/api/income", json={"amount": 100, "source": "Salary"})
    client.put("/api/budget", json={"monthly_amount": 500})
    client.put("/api/category-budgets/Food", json={"monthly_amount": 200})
    client.post("/api/recurring", json={"amount": 5, "category": "Other", "description": "App",
                                        "spent_on": "2099-01-01"})


def test_delete_account_removes_everything(client, anon_client, login_as):
    fill_with_data(client)
    other = login_as("keep-me@example.com")
    fill_with_data(other)
    email = client.get("/api/auth/me").json()["email"]

    response = client.request("DELETE", "/api/auth/me", json={"password": PASSWORD})

    assert response.status_code == 204
    assert client.get("/api/auth/me").status_code == 401            # the token no longer works
    assert login_status(anon_client, email, PASSWORD) == 401
    # the same email can register again, and starts empty
    again = login_as(email)
    assert again.get("/api/expenses").json() == []
    assert again.get("/api/recurring").json() == []
    # the other user's data is untouched
    assert len(other.get("/api/expenses").json()) == 1
    assert len(other.get("/api/recurring").json()) == 1


def test_delete_needs_the_right_password(client):
    response = client.request("DELETE", "/api/auth/me", json={"password": "wrong-password"})
    assert response.status_code == 400
    assert client.get("/api/auth/me").status_code == 200            # still there


def test_settings_need_login(anon_client):
    assert anon_client.patch("/api/auth/me", json={"currency": "USD"}).status_code == 401
    assert anon_client.request("DELETE", "/api/auth/me",
                               json={"password": "x"}).status_code == 401
