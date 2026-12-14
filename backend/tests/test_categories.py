"""Tests for custom categories: create, rename (everywhere), hide, delete (move expenses)."""
import pytest

CATEGORIES = "/api/categories/mine"


def new_category(client, name="Kids school", color="#AA3366", icon="🎒"):
    response = client.post(CATEGORIES, json={"name": name, "color": color, "icon": icon})
    assert response.status_code == 201, response.text
    return response.json()


def spend(client, amount, category, day="2026-12-05"):
    response = client.post("/api/expenses", json={"amount": amount, "category": category,
                                                  "description": "x", "spent_on": day})
    assert response.status_code == 201, response.text
    return response.json()


def names(client):
    return [c["name"] for c in client.get(CATEGORIES).json()]


# ---------- Listing and creating ----------
def test_built_in_categories_come_first(client):
    categories = client.get(CATEGORIES).json()
    assert [c["name"] for c in categories] == ["Food", "Transport", "Bills", "Shopping",
                                               "Health", "Other"]
    food = categories[0]
    assert (food["id"], food["builtin"], food["icon"], food["color"]) == (None, True, "🍔",
                                                                          "#2e86de")


def test_create_and_use_a_category(client):
    category = new_category(client)
    assert category["name"] == "Kids school" and category["color"] == "#aa3366"
    assert (category["builtin"], category["hidden"], category["expense_count"]) == (False,
                                                                                   False, 0)
    spend(client, 300, "Kids school")
    listed = next(c for c in client.get(CATEGORIES).json() if c["name"] == "Kids school")
    assert listed["expense_count"] == 1
    summary = client.get("/api/summary", params={"month": "2026-12"}).json()
    assert summary["by_category"][0]["category"] == "Kids school"


def test_name_is_trimmed(client):
    assert new_category(client, name="  Pets  ")["name"] == "Pets"


@pytest.mark.parametrize("name", ["Food", "food", "  FOOD "])
def test_cannot_copy_a_built_in_name(client, name):
    response = client.post(CATEGORIES, json={"name": name})
    assert response.status_code == 409 and "built-in" in response.json()["detail"]


def test_names_are_unique_ignoring_case(client):
    new_category(client, name="Pets")
    response = client.post(CATEGORIES, json={"name": "PETS"})
    assert response.status_code == 409 and "Pets" in response.json()["detail"]


@pytest.mark.parametrize("body", [
    {"name": ""},
    {"name": "x" * 21},
    {"name": "Kids/School"},
    {"name": "50% off"},
    {"name": "Pets", "color": "red"},
    {"name": "Pets", "color": "#12345"},
    {"name": "Pets", "icon": "abc"},
    {"name": "Pets", "icon": "🐶🐶🐶🐶🐶🐶🐶🐶🐶"},
])
def test_bad_input_is_refused(client, body):
    assert client.post(CATEGORIES, json=body).status_code == 422


def test_at_most_30_own_categories(client):
    for number in range(30):
        new_category(client, name=f"Cat {number}")
    assert client.post(CATEGORIES, json={"name": "One more"}).status_code == 409


def test_a_category_must_exist_to_be_used(client):
    data = {"amount": 10, "category": "Unicorns", "description": "x", "spent_on": "2026-12-05"}
    response = client.post("/api/expenses", json=data)
    assert response.status_code == 422 and response.json()["detail"] == \
        "This category does not exist"
    recurring = {**data, "day_of_month": 1}
    assert client.post("/api/recurring", json=recurring).status_code == 422
    assert client.put("/api/category-budgets/Unicorns",
                      json={"monthly_amount": 100}).status_code == 422
    assert client.post("/api/import/commit", json={"items": [data]}).status_code == 422


# ---------- Privacy ----------
def test_categories_are_private(client, login_as):
    category = new_category(client)
    other = login_as("someone@example.com")
    assert "Kids school" not in names(other)
    data = {"amount": 10, "category": "Kids school", "description": "x",
            "spent_on": "2026-12-05"}
    assert other.post("/api/expenses", json=data).status_code == 422
    url = f"{CATEGORIES}/{category['id']}"
    assert other.put(url, json={"name": "Mine now"}).status_code == 404
    assert other.delete(url).status_code == 404
    other.post(CATEGORIES, json={"name": "Kids school"})   # same name is fine for someone else
    assert "Kids school" in names(other)


def test_household_expenses_keep_built_in_categories(client):
    new_category(client)
    client.post("/api/household", json={"name": "Home"})
    response = client.post("/api/household/expenses", json={
        "amount": 10, "category": "Kids school", "description": "x"})
    assert response.status_code == 422


# ---------- Renaming ----------
def test_rename_changes_every_expense_recurring_and_budget(client):
    category = new_category(client)
    spend(client, 300, "Kids school")
    spend(client, 50, "Food")
    client.post("/api/recurring", json={"amount": 900, "category": "Kids school",
                                        "description": "Fees", "spent_on": "2030-01-01"})
    client.put("/api/category-budgets/Kids school", json={"monthly_amount": 1000})

    response = client.put(f"{CATEGORIES}/{category['id']}",
                          json={"name": "School", "color": "#00aa00", "icon": "🏫"})
    assert response.status_code == 200, response.text
    assert (response.json()["name"], response.json()["expense_count"]) == ("School", 1)

    categories = {e["category"] for e in client.get("/api/expenses").json()}
    assert categories == {"School", "Food"}
    assert client.get("/api/recurring").json()[0]["category"] == "School"
    budgets = client.get("/api/category-budgets", params={"month": "2026-12"}).json()
    school = next(b for b in budgets if b["category"] == "School")
    assert (school["budget"], school["spent"]) == (1000, 300)
    assert "Kids school" not in [b["category"] for b in budgets]


def test_rename_does_not_touch_other_users(client, login_as):
    category = new_category(client)
    other = login_as("someone@example.com")
    other.post(CATEGORIES, json={"name": "Kids school"})
    spend(other, 10, "Kids school")
    client.put(f"{CATEGORIES}/{category['id']}", json={"name": "School"})
    assert other.get("/api/expenses").json()[0]["category"] == "Kids school"


def test_rename_cannot_clash(client):
    new_category(client, name="Pets")
    category = new_category(client)
    url = f"{CATEGORIES}/{category['id']}"
    assert client.put(url, json={"name": "pets"}).status_code == 409
    assert client.put(url, json={"name": "Bills"}).status_code == 409
    # Changing only the case of its own name is fine
    assert client.put(url, json={"name": "KIDS SCHOOL"}).json()["name"] == "KIDS SCHOOL"


# ---------- Hiding ----------
def test_hidden_category_keeps_its_history(client):
    category = new_category(client)
    spend(client, 300, "Kids school")
    hidden = client.put(f"{CATEGORIES}/{category['id']}",
                        json={"name": "Kids school", "hidden": True}).json()
    assert hidden["hidden"] is True
    assert client.get("/api/expenses").json()[0]["category"] == "Kids school"
    budgets = client.get("/api/category-budgets", params={"month": "2026-12"}).json()
    assert "Kids school" in [b["category"] for b in budgets]     # it still has spending


def test_hidden_unused_category_is_left_out_of_budgets(client):
    category = new_category(client)
    client.put(f"{CATEGORIES}/{category['id']}", json={"name": "Kids school", "hidden": True})
    budgets = client.get("/api/category-budgets", params={"month": "2026-12"}).json()
    assert "Kids school" not in [b["category"] for b in budgets]
    month = client.get("/api/reports/compare", params={"month": "2026-12"}).json()
    assert "Kids school" not in [c["category"] for c in month["categories"]]


# ---------- Deleting ----------
def test_delete_moves_expenses_to_other_by_default(client):
    category = new_category(client)
    spend(client, 300, "Kids school")
    client.put("/api/category-budgets/Kids school", json={"monthly_amount": 1000})
    assert client.delete(f"{CATEGORIES}/{category['id']}").status_code == 204
    assert client.get("/api/expenses").json()[0]["category"] == "Other"
    assert "Kids school" not in names(client)
    budgets = client.get("/api/category-budgets", params={"month": "2026-12"}).json()
    assert "Kids school" not in [b["category"] for b in budgets]


def test_delete_can_move_to_another_own_category(client):
    pets = new_category(client, name="Pets")
    vet = new_category(client, name="Vet")
    spend(client, 80, "Vet")
    client.post("/api/recurring", json={"amount": 30, "category": "Vet",
                                        "description": "Insurance", "spent_on": "2030-01-01"})
    response = client.delete(f"{CATEGORIES}/{vet['id']}", params={"move_to": "Pets"})
    assert response.status_code == 204
    assert client.get("/api/expenses").json()[0]["category"] == "Pets"
    assert client.get("/api/recurring").json()[0]["category"] == "Pets"
    assert next(c for c in client.get(CATEGORIES).json()
                if c["id"] == pets["id"])["expense_count"] == 1


@pytest.mark.parametrize("move_to", ["Kids school", "Unicorns"])
def test_delete_needs_a_real_other_category(client, move_to):
    category = new_category(client)
    spend(client, 300, "Kids school")
    response = client.delete(f"{CATEGORIES}/{category['id']}", params={"move_to": move_to})
    assert response.status_code == 409
    assert client.get("/api/expenses").json()[0]["category"] == "Kids school"   # unchanged


def test_built_in_categories_cannot_be_changed(client):
    assert client.put(f"{CATEGORIES}/0", json={"name": "Groceries"}).status_code == 404


# ---------- Reports and import ----------
def test_reports_show_custom_categories(client):
    new_category(client)
    spend(client, 300, "Kids school", day="2026-12-05")
    spend(client, 100, "Kids school", day="2026-11-05")
    month = client.get("/api/reports/compare", params={"month": "2026-12"}).json()
    school = next(c for c in month["categories"] if c["category"] == "Kids school")
    assert (school["this_month"], school["last_month"], school["change"]) == (300, 100, 200)
    year = client.get("/api/reports/year", params={"year": 2026}).json()
    assert year["by_category"][0] == {"category": "Kids school", "total": 400, "percent": 100}


def test_import_learns_a_custom_category(client):
    new_category(client, name="Pets")
    data = {"amount": 40, "category": "Pets", "description": "PetZone Doha",
            "spent_on": "2026-12-01"}
    client.post("/api/expenses", json=data)
    csv = "Date,Description,Amount\n2026-12-10,PETZONE DOHA,-55.00\n"
    preview = client.post("/api/import/preview",
                          files={"file": ("bank.csv", csv, "text/csv")}).json()
    row = preview["rows"][0]
    assert (row["category"], row["category_source"]) == ("Pets", "learned")
