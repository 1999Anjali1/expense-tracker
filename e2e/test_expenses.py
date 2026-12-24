"""Adding, finding and deleting expenses; budgets."""
from playwright.sync_api import Page, expect


def add_expense(page: Page, amount: str, description: str) -> None:
    page.get_by_role("button", name="Add expense", exact=True).click()
    form = page.locator("app-expense-form")
    form.get_by_label("Amount").fill(amount)
    form.get_by_label("Description", exact=True).fill(description)
    form.get_by_role("button", name="Add").click()
    # Wait like a person would: the form closes when the save is done, and the row appears.
    # (Without this the next "+ Add expense" could start while the save is still running.)
    expect(form).to_be_hidden()
    expect(page.get_by_role("row", name=description)).to_be_visible()


def test_add_search_and_delete_an_expense(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Expenses").click()
    add_expense(page, "42.50", "Karak with friends")
    add_expense(page, "15", "Bus ticket")

    row = page.get_by_role("row", name="Karak with friends")
    expect(row).to_contain_text("42.50")
    # The list is grouped by day: both were added today, under one "Today" heading with the day's total
    today = page.get_by_role("rowheader", name="Today")
    expect(today).to_have_count(1)
    expect(page.get_by_role("row", name="Today")).to_contain_text("57.50")

    page.get_by_placeholder("Search description...").fill("karak")
    expect(page.get_by_role("row", name="Bus ticket")).to_have_count(0)
    expect(row).to_be_visible()

    # Delete goes at once; the message at the bottom offers Undo
    row.get_by_role("button", name="Delete").click()
    expect(page.get_by_role("row", name="Karak with friends")).to_have_count(0)
    expect(page.get_by_text('Deleted "Karak with friends".')).to_be_visible()

    page.get_by_role("button", name="Undo").click()
    expect(page.get_by_text('"Karak with friends" is back.')).to_be_visible()
    expect(row).to_contain_text("42.50")


def test_set_a_budget_for_a_category(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Budgets").click()
    food = page.locator(".budget", has_text="Food")
    expect(food).to_contain_text("No limit set")
    food.get_by_label("Monthly limit for Food").fill("800")
    food.get_by_role("button", name="Set limit").click()
    expect(food).to_contain_text("On track")
