"""The subscription finder: payments that come back every month become recurring expenses."""
from datetime import date, timedelta

from playwright.sync_api import APIRequestContext, Page, expect

from conftest import PASSWORD, log_in


def months_before(when: date, n: int) -> date:
    year, month = when.year, when.month - n
    while month < 1:
        year, month = year - 1, month + 12
    return date(year, month, min(when.day, 28))


def test_find_a_subscription_and_make_it_recurring(page: Page, api: APIRequestContext,
                                                    new_user):
    # 4 months of the same gym payment (added quickly through the API), the last 10 days ago
    email = new_user()
    token = api.post("/api/auth/login",
                     form={"username": email, "password": PASSWORD}).json()["access_token"]
    last = date.today() - timedelta(days=10)
    for n in range(3, -1, -1):
        when = months_before(last, n)
        response = api.post("/api/expenses", headers={"Authorization": f"Bearer {token}"}, data={
            "amount": 250, "category": "Health", "description": f"Fitness First {when:%b}",
            "spent_on": when.isoformat()})
        assert response.ok, response.text()

    log_in(page, email)
    page.get_by_role("link", name="Recurring").click()
    finder = page.get_by_role("region", name="Repeating payments found")
    expect(finder).to_contain_text("Fitness First")
    expect(finder).to_contain_text("paid 4 times")
    expect(finder).to_contain_text("3,000.00 a year")

    page.get_by_role("button", name="Make Fitness First recurring").click()
    expect(page.get_by_text('"Fitness First" is now a recurring expense')).to_be_visible()
    expect(finder).to_have_count(0)                     # nothing left to suggest
    expect(page.get_by_role("row", name="Fitness First")).to_contain_text("250.00")
