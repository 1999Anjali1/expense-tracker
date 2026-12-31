"""A budget that adds its unspent money to the next month."""
from datetime import date, timedelta

import requests
from conftest import PASSWORD, log_in
from playwright.sync_api import Page, expect

LAST_MONTH = (date.today().replace(day=1) - timedelta(days=1)).strftime("%Y-%m")


def test_unspent_money_is_added_to_the_next_month(page: Page, base_url: str, new_user):
    email = new_user()
    api = requests.Session()
    token = api.post(f"{base_url}/api/auth/login",
                     data={"username": email, "password": PASSWORD}).json()["access_token"]
    api.headers["Authorization"] = f"Bearer {token}"
    # Last month: 800 for food, 300 spent, carrying over turned on then
    api.put(f"{base_url}/api/category-budgets/Food",
            json={"monthly_amount": 800, "carry_over": True, "month": LAST_MONTH})
    api.post(f"{base_url}/api/expenses", json={"amount": 300, "category": "Food",
             "description": "Groceries", "spent_on": f"{LAST_MONTH}-10"})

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
