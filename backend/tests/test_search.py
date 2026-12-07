"""Tests for GET /api/expenses/search (search, filters, sorting, pagination)."""
import pytest

ITEMS = [
    (100, "Food", "Lulu groceries", "2026-12-01"),
    (20, "Transport", "Karwa taxi", "2026-12-02"),
    (500, "Bills", "Electricity", "2026-12-03"),
    (35.5, "Food", "LULU snacks", "2026-11-15"),
    (75, "Shopping", "100% cotton shirt", "2026-10-20"),
]


@pytest.fixture
def filled(client):
    for amount, category, description, spent_on in ITEMS:
        client.post("/api/expenses", json={"amount": amount, "category": category,
                                           "description": description, "spent_on": spent_on})
    return client


def search(client, **params):
    response = client.get("/api/expenses/search", params=params)
    assert response.status_code == 200, response.text
    return response.json()


def descriptions(page):
    return [item["description"] for item in page["items"]]


def test_default_is_newest_first(filled):
    page = search(filled)
    assert page["total"] == 5
    assert descriptions(page)[0] == "Electricity"
    assert (page["page"], page["pages"]) == (1, 1)


def test_text_search_ignores_upper_and_lower_case(filled):
    assert sorted(descriptions(search(filled, q="lulu"))) == ["LULU snacks", "Lulu groceries"]


def test_percent_sign_is_searched_as_normal_text(filled):
    assert descriptions(search(filled, q="100%")) == ["100% cotton shirt"]


def test_filters_can_be_combined(filled):
    page = search(filled, category="Food", date_from="2026-12-01", date_to="2026-12-31")
    assert descriptions(page) == ["Lulu groceries"]


@pytest.mark.parametrize(
    ("sort", "first"),
    [("amount", "Karwa taxi"), ("-amount", "Electricity"), ("date", "100% cotton shirt"),
     ("description", "100% cotton shirt"), ("-category", "Karwa taxi")],
)
def test_sorting(filled, sort, first):
    assert descriptions(search(filled, sort=sort))[0] == first


def test_pagination(filled):
    page2 = search(filled, sort="amount", page=2, page_size=2)
    assert descriptions(page2) == ["100% cotton shirt", "Lulu groceries"]   # 3rd and 4th cheapest
    assert (page2["total"], page2["pages"]) == (5, 3)
    assert search(filled, page=9, page_size=2)["items"] == []          # past the end: empty


def test_invalid_parameters_are_rejected(filled):
    for params in [{"sort": "price"}, {"page": 0}, {"page_size": 500},
                   {"date_from": "2026-12-31", "date_to": "2026-12-01"}]:
        assert filled.get("/api/expenses/search", params=params).status_code == 422, params


def test_search_only_finds_own_expenses(filled, login_as):
    other = login_as("ravi@example.com")
    assert other.get("/api/expenses/search").json()["total"] == 0


def test_search_needs_login(anon_client):
    assert anon_client.get("/api/expenses/search").status_code == 401
