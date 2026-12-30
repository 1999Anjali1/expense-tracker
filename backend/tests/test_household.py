"""Tests for the shared household: roles, invites, splitting, balances, settling up."""
import re
from datetime import UTC, datetime, timedelta

import pytest

from app import email as email_module
from app.models import HouseholdInvite
from app.services.household_service import simplify_debts, split_equally
from tests.conftest import PASSWORD

ANJALI, SUDHEESH, GUEST = "anjali@example.com", "sudheesh@example.com", "guest@example.com"


# ---------- Pure rules ----------
@pytest.mark.parametrize(("amount", "people", "expected"), [
    (100, 2, [50, 50]), (100, 3, [33.34, 33.33, 33.33]), (0.05, 2, [0.03, 0.02]),
    (10, 1, [10]), (200.01, 4, [50.01, 50, 50, 50]),
])
def test_split_equally_adds_up_exactly(amount, people, expected):
    shares = split_equally(amount, people)
    assert shares == expected
    assert round(sum(shares), 2) == amount


def test_simplify_debts_uses_few_payments():
    debts = simplify_debts({1: 60, 2: -40, 3: -20, 4: 0})
    assert [(d.from_user_id, d.to_user_id, d.amount) for d in debts] == [(2, 1, 40), (3, 1, 20)]
    assert simplify_debts({1: 0.004, 2: -0.004}) == []          # under half a cent: settled


# ---------- Helpers ----------
@pytest.fixture(autouse=True)
def empty_outbox():
    email_module.SENT.clear()


@pytest.fixture
def people(login_as):
    """Anjali owns 'Our home'; Sudheesh joined with an invite. Returns clients and user ids."""
    anjali, sudheesh = login_as(ANJALI), login_as(SUDHEESH)
    assert anjali.post("/api/household", json={"name": "Our home"}).status_code == 201
    invite = anjali.post("/api/household/invites", json={"email": SUDHEESH}).json()
    token = invite["link"].split("token=")[1]
    assert sudheesh.post("/api/household/join", json={"token": token}).status_code == 200
    ids = {m["email"]: m["user_id"] for m in anjali.get("/api/household").json()["members"]}
    return anjali, sudheesh, ids[ANJALI], ids[SUDHEESH]


def add(client, amount, **extra):
    body = {"amount": amount, "category": "Food", "description": "Groceries", **extra}
    response = client.post("/api/household/expenses", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def balance(client, user_id):
    members = client.get("/api/household").json()["members"]
    return next(m["balance"] for m in members if m["user_id"] == user_id)


# ---------- Creating and viewing ----------
def test_no_household_yet(client):
    assert client.get("/api/household").json() is None


def test_create_makes_you_the_owner(client):
    created = client.post("/api/household", json={"name": " Our home "}).json()
    assert (created["name"], created["my_role"]) == ("Our home", "owner")
    assert [m["role"] for m in created["members"]] == ["owner"]
    assert client.post("/api/household", json={"name": "Second"}).status_code == 409


# ---------- Invites ----------
def test_invite_is_emailed_and_joining_works(people):
    anjali, sudheesh, a_id, s_id = people
    [sent] = email_module.SENT
    assert sent.to == SUDHEESH and "Our home" in sent.subject
    assert "household/join?token=" in sent.text
    view = sudheesh.get("/api/household").json()
    assert (view["name"], view["my_role"]) == ("Our home", "member")
    assert view["invites"] == []                                 # members don't see invites
    assert anjali.get("/api/household").json()["invites"] == []  # the invite was used


def test_invite_works_only_for_its_email(login_as):
    owner, stranger = login_as(ANJALI), login_as(GUEST)
    owner.post("/api/household", json={"name": "Home"})
    link = owner.post("/api/household/invites", json={"email": SUDHEESH}).json()["link"]
    token = link.split("token=")[1]
    preview = stranger.get("/api/household/invites/preview", params={"token": token}).json()
    assert (preview["household_name"], preview["invited_email"]) == ("Home", SUDHEESH)
    response = stranger.post("/api/household/join", json={"token": token})
    assert response.status_code == 403 and SUDHEESH in response.json()["detail"]


def test_invite_can_be_used_once_and_expires(people, login_as, db_session):
    anjali, sudheesh, *_ = people
    token = re.search(r"token=([\w-]+)", email_module.SENT[0].text).group(1)
    assert sudheesh.post("/api/household/join", json={"token": token}).status_code == 400
    guest = login_as(GUEST)
    second = anjali.post("/api/household/invites", json={"email": GUEST}).json()
    db_session.query(HouseholdInvite).filter_by(id=second["id"]).update(
        {"expires_at": datetime.now(UTC) - timedelta(seconds=1)})
    db_session.commit()
    expired = guest.post("/api/household/join", json={"token": second["link"].split("=")[1]})
    assert expired.status_code == 400


def test_only_the_owner_invites_and_cancels(people):
    anjali, sudheesh, *_ = people
    assert sudheesh.post("/api/household/invites", json={"email": GUEST}).status_code == 403
    invite = anjali.post("/api/household/invites", json={"email": GUEST}).json()
    assert [i["email"] for i in anjali.get("/api/household").json()["invites"]] == [GUEST]
    assert sudheesh.delete(f"/api/household/invites/{invite['id']}").status_code == 403
    assert anjali.delete(f"/api/household/invites/{invite['id']}").status_code == 204
    assert anjali.post("/api/household/invites", json={"email": SUDHEESH}).status_code == 409


def test_cannot_join_a_second_household(people, login_as):
    anjali, sudheesh, *_ = people
    other_owner = login_as(GUEST)
    other_owner.post("/api/household", json={"name": "Other"})
    link = other_owner.post("/api/household/invites", json={"email": SUDHEESH}).json()["link"]
    response = sudheesh.post("/api/household/join", json={"token": link.split("=")[1]})
    assert response.status_code == 409


# ---------- Shared expenses and balances ----------
def test_split_between_everyone_by_default(people):
    anjali, sudheesh, a_id, s_id = people
    expense = add(anjali, 300)
    assert expense["paid_by_id"] == a_id
    assert sorted(s["amount"] for s in expense["shares"]) == [150, 150]
    assert (balance(anjali, a_id), balance(anjali, s_id)) == (150, -150)
    debts = anjali.get("/api/household").json()["debts"]
    assert debts == [{"from_user_id": s_id, "to_user_id": a_id, "amount": 150}]


def test_paid_by_someone_else_and_split_with_one_person(people):
    anjali, sudheesh, a_id, s_id = people
    add(anjali, 80, paid_by_id=s_id, split_between=[a_id])        # Sudheesh paid for Anjali
    assert (balance(anjali, a_id), balance(anjali, s_id)) == (-80, 80)


def test_settling_up_brings_balances_to_zero(people):
    anjali, sudheesh, a_id, s_id = people
    add(anjali, 300)
    payment = sudheesh.post("/api/household/settlements", json={"to_user_id": a_id, "amount": 150})
    assert payment.status_code == 201 and payment.json()["from_user_id"] == s_id
    assert (balance(anjali, a_id), balance(anjali, s_id)) == (0, 0)
    assert anjali.get("/api/household").json()["debts"] == []
    assert len(anjali.get("/api/household/settlements").json()) == 1


def test_settlement_rules(people):
    anjali, sudheesh, a_id, s_id = people
    assert anjali.post("/api/household/settlements",
                       json={"to_user_id": a_id, "amount": 5}).status_code == 422
    paid = sudheesh.post("/api/household/settlements", json={"to_user_id": a_id, "amount": 5})
    # the payer or the owner may delete it
    assert anjali.delete(f"/api/household/settlements/{paid.json()['id']}").status_code == 204


def test_people_in_an_expense_must_be_members(people, login_as):
    anjali, *_ = people
    stranger_id = login_as(GUEST).get("/api/auth/me").json()["id"]
    body = {"amount": 10, "category": "Food", "description": "x"}
    assert anjali.post("/api/household/expenses",
                       json={**body, "split_between": [stranger_id]}).status_code == 422
    assert anjali.post("/api/household/expenses",
                       json={**body, "paid_by_id": stranger_id}).status_code == 422


def test_who_can_change_an_expense(people):
    anjali, sudheesh, a_id, s_id = people
    by_anjali = add(anjali, 100)
    by_sudheesh = add(sudheesh, 40)
    body = {"amount": 60, "category": "Bills", "description": "Water"}
    assert sudheesh.put(f"/api/household/expenses/{by_anjali['id']}", json=body).status_code == 403
    assert sudheesh.delete(f"/api/household/expenses/{by_anjali['id']}").status_code == 403
    updated = sudheesh.put(f"/api/household/expenses/{by_sudheesh['id']}", json=body).json()
    assert (updated["amount"], updated["description"]) == (60, "Water")
    assert sorted(s["amount"] for s in updated["shares"]) == [30, 30]
    # the owner may change anyone's
    assert anjali.delete(f"/api/household/expenses/{by_sudheesh['id']}").status_code == 204


def test_list_by_month(people):
    anjali, sudheesh, *_ = people
    add(anjali, 10, spent_on="2026-11-30")
    add(anjali, 20, spent_on="2026-12-01")
    december = sudheesh.get("/api/household/expenses", params={"month": "2026-12"}).json()
    assert [e["amount"] for e in december] == [20]


def test_personal_data_stays_private(people):
    anjali, sudheesh, *_ = people
    anjali.post("/api/expenses", json={"amount": 99, "category": "Food", "description": "Mine"})
    assert sudheesh.get("/api/expenses").json() == []
    add(anjali, 50)
    assert len(anjali.get("/api/expenses").json()) == 1          # shared ones are separate


# ---------- Leaving, removing, ownership ----------
def test_leave_only_when_settled(people):
    anjali, sudheesh, a_id, s_id = people
    add(anjali, 100)
    response = sudheesh.post("/api/household/leave")
    assert response.status_code == 400 and "settle up" in response.json()["detail"]
    sudheesh.post("/api/household/settlements", json={"to_user_id": a_id, "amount": 50})
    assert sudheesh.post("/api/household/leave").status_code == 204
    assert sudheesh.get("/api/household").json() is None
    assert [m["user_id"] for m in anjali.get("/api/household").json()["members"]] == [a_id]


def test_owner_hands_over_before_leaving(people):
    anjali, sudheesh, a_id, s_id = people
    assert anjali.post("/api/household/leave").status_code == 400
    assert sudheesh.post(f"/api/household/members/{a_id}/make-owner").status_code == 403
    assert anjali.post(f"/api/household/members/{s_id}/make-owner").status_code == 204
    assert sudheesh.get("/api/household").json()["my_role"] == "owner"
    assert anjali.post("/api/household/leave").status_code == 204


def test_owner_removes_a_settled_member(people):
    anjali, sudheesh, a_id, s_id = people
    assert sudheesh.delete(f"/api/household/members/{a_id}").status_code == 403
    assert anjali.delete(f"/api/household/members/{a_id}").status_code == 400
    assert anjali.delete(f"/api/household/members/{s_id}").status_code == 204
    assert sudheesh.get("/api/household").json() is None


def test_rename_and_delete(people):
    anjali, sudheesh, *_ = people
    assert sudheesh.put("/api/household", json={"name": "Mine"}).status_code == 403
    assert anjali.put("/api/household", json={"name": "Villa 12"}).json()["name"] == "Villa 12"
    add(anjali, 30)
    assert sudheesh.delete("/api/household").status_code == 403
    assert anjali.delete("/api/household").status_code == 204
    assert sudheesh.get("/api/household").json() is None


def test_deleting_your_account_keeps_the_household_going(people):
    anjali, sudheesh, a_id, s_id = people
    add(anjali, 100)
    response = anjali.request("DELETE", "/api/auth/me", json={"password": PASSWORD})
    assert response.status_code == 204
    view = sudheesh.get("/api/household").json()
    assert view["my_role"] == "owner"                             # ownership moved on
    assert [m["user_id"] for m in view["members"]] == [s_id]
    expense = sudheesh.get("/api/household/expenses").json()[0]
    assert expense["paid_by_id"] is None                          # "former member"


def test_last_member_deleting_account_removes_household(client):
    client.post("/api/household", json={"name": "Solo"})
    assert client.request("DELETE", "/api/auth/me", json={"password": PASSWORD}).status_code == 204


def test_needs_a_household(client):
    assert client.get("/api/household/expenses").status_code == 404
    assert client.post("/api/household/leave").status_code == 404


def test_requires_login(anon_client):
    assert anon_client.get("/api/household").status_code == 401


def test_deleting_an_account_also_removes_its_email_from_invites(people, db_session):
    """An accepted invite knows the person by email address: it must not stay behind."""
    def invites() -> int:
        db_session.expire_all()
        return db_session.query(HouseholdInvite).filter_by(email=SUDHEESH).count()

    assert invites() == 1
    response = people[1].request("DELETE", "/api/auth/me", json={"password": PASSWORD})
    assert response.status_code == 204
    assert invites() == 0
