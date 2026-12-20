"""The month calendar: spending per day, the details of one day, and bills to come."""
from datetime import date

from playwright.sync_api import Page, expect


def add_expense(page: Page, amount: str, description: str, day: str) -> None:
    page.get_by_role("button", name="Add expense", exact=True).click()
    form = page.locator("app-expense-form")
    form.get_by_label("Amount").fill(amount)
    form.get_by_label("Description", exact=True).fill(description)
    form.get_by_label("Date").fill(day)
    form.get_by_role("button", name="Add").click()
    expect(form).to_be_hidden()
    expect(page.get_by_role("row", name=description)).to_be_visible()


def test_calendar_shows_each_day(user_page: Page):
    page = user_page
    today = date.today()
    first = today.replace(day=1).isoformat()
    page.get_by_role("link", name="Expenses").click()
    add_expense(page, "30", "Karak and snacks", first)
    add_expense(page, "53.50", "Lulu groceries", first)

    page.get_by_role("link", name="Calendar").click()
    month = today.strftime("%B %Y")
    expect(page.get_by_text(month, exact=True)).to_be_visible()
    day_one = page.get_by_role("button", name=f"1 {month}, spent 83.50 on 2 expenses")
    expect(day_one).to_contain_text("84")                    # rounded in the square

    day_one.click()
    details = page.get_by_role("region", name="Selected day")
    expect(details).to_contain_text("Lulu groceries")
    expect(details).to_contain_text("Karak and snacks")
    expect(details).to_contain_text("83.50")

    # Next month: nothing spent yet
    page.get_by_role("button", name="Next month").click()
    expect(page.get_by_role("region", name="Days of the month")).not_to_contain_text("84")
    page.get_by_role("button", name="Today").click()
    expect(page.get_by_text(month, exact=True)).to_be_visible()
