"""An expense paid in another currency is converted to your own currency."""
from playwright.sync_api import Page, expect


def test_expense_paid_in_rupees(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Expenses").click()
    page.get_by_role("button", name="Add expense", exact=True).click()
    form = page.locator("app-expense-form")
    form.get_by_label("Currency").select_option("INR")
    form.get_by_label("Amount in INR").fill("1000")
    form.get_by_label("Description", exact=True).fill("Dosa in Kochi")

    # The app looks up the rate of that day (on a test machine without internet it can't;
    # either way, wait for it, then type the bank's rate)
    expect(form.get_by_text("Getting the rate…")).to_be_hidden(timeout=30_000)
    form.get_by_label("Exchange rate").fill("0.0437")
    expect(form.get_by_role("status")).to_contain_text("43.70")
    form.get_by_role("button", name="Add").click()
    expect(form).to_be_hidden()

    row = page.get_by_role("row", name="Dosa in Kochi")
    expect(row).to_contain_text("43.70")
    expect(row).to_contain_text("INR 1000.00")

    # Editing shows what was paid in rupees, and the rate used
    row.get_by_role("button", name="Edit").click()
    expect(form.get_by_label("Currency")).to_have_value("INR")
    expect(form.get_by_label("Amount in INR")).to_have_value("1000")
    expect(form.get_by_label("Exchange rate")).to_have_value("0.0437")
