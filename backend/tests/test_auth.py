"""Tests for registering, logging in, and protected endpoints."""
from app.security import create_access_token, read_access_token

USER = {"email": "Anjali@Example.com", "password": "secret-pass-123"}


def test_register_and_login(anon_client):
    response = anon_client.post("/api/auth/register", json=USER)
    assert response.status_code == 201
    assert response.json() == {"id": 1, "email": "anjali@example.com",   # stored in lowercase
                               "currency": "QAR", "bill_reminders": False,
                               "totp_enabled": False}
    assert "password" not in response.text                               # never sent back

    login = anon_client.post("/api/auth/login",
                             data={"username": "anjali@example.com", "password": USER["password"]})
    assert login.status_code == 200
    assert login.json()["token_type"] == "bearer"

    token = login.json()["access_token"]
    me = anon_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "anjali@example.com"


def test_register_twice_gives_409(anon_client):
    anon_client.post("/api/auth/register", json=USER)
    assert anon_client.post("/api/auth/register", json=USER).status_code == 409


def test_register_validation(anon_client):
    bad = [{"email": "not-an-email", "password": "secret-pass-123"},
           {"email": "a@example.com", "password": "short"}]
    for data in bad:
        assert anon_client.post("/api/auth/register", json=data).status_code == 422


def test_wrong_password_gives_401(anon_client):
    anon_client.post("/api/auth/register", json=USER)
    response = anon_client.post("/api/auth/login",
                                data={"username": USER["email"], "password": "wrong-password"})
    assert response.status_code == 401


def test_protected_endpoints_need_login(anon_client):
    for path in ["/api/expenses", "/api/summary", "/api/budget", "/api/auth/me"]:
        assert anon_client.get(path).status_code == 401, path
    bad_token = {"Authorization": "Bearer not-a-real-token"}
    assert anon_client.get("/api/expenses", headers=bad_token).status_code == 401


def test_categories_are_public(anon_client):
    assert anon_client.get("/api/categories").status_code == 200


def test_token_round_trip():
    assert read_access_token(create_access_token(42)) == (42, 0)
    assert read_access_token(create_access_token(42, version=3)) == (42, 3)
    assert read_access_token("garbage") is None


def test_users_only_see_their_own_data(login_as):
    anjali = login_as("anjali@example.com")
    ravi = login_as("ravi@example.com")
    data = {"amount": 50, "category": "Food", "description": "Anjali's lunch"}
    expense_id = anjali.post("/api/expenses", json=data).json()["id"]
    anjali.put("/api/budget", json={"monthly_amount": 1000})

    assert ravi.get("/api/expenses").json() == []                     # Ravi sees nothing
    assert ravi.get(f"/api/expenses/{expense_id}").status_code == 404  # can't read it
    assert ravi.delete(f"/api/expenses/{expense_id}").status_code == 404   # can't delete it
    assert ravi.get("/api/budget").json() == {"monthly_amount": None}
    assert ravi.get("/api/summary").json()["total"] == 0
    assert len(anjali.get("/api/expenses").json()) == 1               # Anjali's data is safe
