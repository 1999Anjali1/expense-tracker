"""A budget that adds its unspent money to the next month."""
from datetime import date, timedelta

from conftest import PASSWORD, log_in
from playwright.sync_api import APIRequestContext, Page, expect

LAST_MONTH = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def test_unspent_money_is_added_to_the_next_month(page: Page, api: APIRequestContext, new_user):
    email = new_user()
    login = api.post("/api/auth/login", form={"username": email, "password": PASSWORD})
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    # Last month: 800 for food, 300 spent, carrying over turned on then
    limit = {"monthly_amount": 800, "carry_over": True, "month": LAST_MONTH}
    assert api.put("/api/category-budgets/Food", data=limit, headers=headers).ok
    expense = {"amount": 300, "category": "Food", "description": "Groceries",
               "spent_on": f"{LAST_MONTH}-10"}
    assert api.post("/api/expenses", data=expense, headers=headers).ok

    log_in(page, email)
    expect(page).to_have_url("/dashboard")
    page.goto("/budgets")
    food = page.locator("section.budget", has=page.get_by_role("heading", name="Food"))
    expect(food).to_contain_text("QAR 0.00 spent of QAR 1,300.00")
    expect(food).to_contain_text("Includes QAR 500.00 left from earlier months")
    expect(food.get_by_label("Monthly limit for Food")).to_have_value("800")

    box = food.get_by_label("Add unspent money to the next month")
    expect(box).to_be_checked()
    box.uncheck()
    expect(food).to_contain_text("QAR 0.00 spent of QAR 800.00")
    expect(food).not_to_contain_text("Includes")
    page.reload()
    expect(box).not_to_be_checked()


def test_the_monthly_budget_has_the_option_too(user_page: Page):
    user_page.goto("/dashboard")
    box = user_page.get_by_label("Add unspent money to the next month")
    expect(box).to_have_count(0)                         # nothing to carry without a budget
    user_page.get_by_label("Set monthly budget").fill("2000")
    user_page.get_by_role("button", name="Save budget").click()
    box.check()
    expect(user_page.get_by_text("Left to spend")).to_be_visible()
    user_page.reload()
    expect(box).to_be_checked()
