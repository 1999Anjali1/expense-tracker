"""Tests for tags: adding them to expenses, searching, totals, rename/merge and delete."""
import pytest


def spend(client, amount, tags, category="Food", day="2026-12-05", description="x"):
    response = client.post("/api/expenses", json={
        "amount": amount, "category": category, "description": description,
        "spent_on": day, "tags": tags})
    assert response.status_code == 201, response.text
    return response.json()


def tags_list(client, **params):
    return client.get("/api/tags", params=params).json()


def search(client, tag):
    return client.get("/api/expenses/search", params={"tag": tag}).json()


# ---------- Adding ----------
def test_tags_are_cleaned_and_sorted(client):
    expense = spend(client, 50, [" #Trip India ", "WORK", "trip-india", "work"])
    assert expense["tags"] == ["trip-india", "work"]
    assert client.get(f"/api/expenses/{expense['id']}").json()["tags"] == ["trip-india", "work"]


def test_tags_are_optional(client):
    response = client.post("/api/expenses", json={
        "amount": 5, "category": "Food", "description": "x", "spent_on": "2026-12-05"})
    assert response.json()["tags"] == []


def test_arabic_letters_are_fine(client):
    assert spend(client, 10, ["رمضان"])["tags"] == ["رمضان"]


@pytest.mark.parametrize("tags", [
    [""], ["#"], ["a" * 21], ["no/slash"], ["semi;colon"], [f"t{n}" for n in range(11)],
])
def test_bad_tags_are_refused(client, tags):
    response = client.post("/api/expenses", json={
        "amount": 5, "category": "Food", "description": "x", "spent_on": "2026-12-05",
        "tags": tags})
    assert response.status_code == 422


def test_editing_replaces_the_tags_and_drops_unused_ones(client):
    expense = spend(client, 50, ["trip", "work"])
    data = {"amount": 50, "category": "Food", "description": "x", "spent_on": "2026-12-05",
            "tags": ["trip", "family"]}
    updated = client.put(f"/api/expenses/{expense['id']}", json=data).json()
    assert updated["tags"] == ["family", "trip"]
    assert [t["name"] for t in tags_list(client)] == ["family", "trip"]   # "work" is gone


def test_deleting_the_last_expense_removes_the_tag(client):
    expense = spend(client, 50, ["one-off"])
    client.delete(f"/api/expenses/{expense['id']}")
    assert tags_list(client) == []


# ---------- Searching and totals ----------
def test_search_by_tag(client):
    spend(client, 100, ["trip-india"], description="Flights")
    spend(client, 40, ["trip-india", "food"], description="Dinner")
    spend(client, 10, [], description="Coffee")
    found = search(client, "trip-india")
    assert (found["total"], {e["description"] for e in found["items"]}) == (2, {"Flights",
                                                                                "Dinner"})
    assert search(client, "#Trip-India")["total"] == 2        # cleaned like when adding
    assert search(client, "nothing")["total"] == 0


def test_totals_per_tag(client):
    spend(client, 100, ["trip-india"], day="2026-11-20")
    spend(client, 40, ["trip-india", "food"])
    spend(client, 15, ["food"])
    assert tags_list(client) == [
        {"name": "trip-india", "count": 2, "total": 140},
        {"name": "food", "count": 2, "total": 55},
    ]
    december = tags_list(client, date_from="2026-12-01", date_to="2026-12-31")
    assert december == [{"name": "food", "count": 2, "total": 55},
                        {"name": "trip-india", "count": 1, "total": 40}]


def test_tags_are_private(client, login_as):
    spend(client, 100, ["secret-plan"])
    other = login_as("someone@example.com")
    assert tags_list(other) == []
    assert search(other, "secret-plan")["total"] == 0
    assert other.put("/api/tags/secret-plan", json={"name": "mine"}).status_code == 404
    assert other.delete("/api/tags/secret-plan").status_code == 404
    spend(other, 5, ["secret-plan"])                         # same name: their own tag
    assert search(client, "secret-plan")["total"] == 1


# ---------- Rename, merge, delete ----------
def test_rename_a_tag(client):
    expense = spend(client, 100, ["tirp"])
    response = client.put("/api/tags/tirp", json={"name": "Trip"})
    assert response.status_code == 200
    assert response.json() == [{"name": "trip", "count": 1, "total": 100}]
    assert client.get(f"/api/expenses/{expense['id']}").json()["tags"] == ["trip"]


def test_rename_onto_an_existing_tag_merges(client):
    spend(client, 100, ["holiday"])
    spend(client, 50, ["holiday", "vacation"])      # has both: must not get "holiday" twice
    spend(client, 30, ["vacation"])
    assert client.put("/api/tags/vacation", json={"name": "holiday"}).status_code == 200
    assert tags_list(client) == [{"name": "holiday", "count": 3, "total": 180}]
    assert all(e["tags"] == ["holiday"] for e in client.get("/api/expenses").json())


def test_delete_a_tag_keeps_the_expenses(client):
    spend(client, 100, ["temp", "keep"])
    assert client.delete("/api/tags/temp").status_code == 204
    expenses = client.get("/api/expenses").json()
    assert len(expenses) == 1 and expenses[0]["tags"] == ["keep"]
    assert client.delete("/api/tags/temp").status_code == 404


def test_bad_rename_is_refused(client):
    spend(client, 100, ["trip"])
    assert client.put("/api/tags/trip", json={"name": "two words!"}).status_code == 422
    assert client.put("/api/tags/missing", json={"name": "x"}).status_code == 404


def test_deleting_the_account_removes_tags(client, db_session):
    from sqlalchemy import func, select

    from app.models import Tag, expense_tags
    spend(client, 100, ["trip"])
    response = client.request("DELETE", "/api/auth/me", json={"password": "secret-pass-123"})
    assert response.status_code == 204, response.text
    assert db_session.scalar(select(func.count()).select_from(Tag)) == 0
    assert db_session.scalar(select(func.count()).select_from(expense_tags)) == 0
