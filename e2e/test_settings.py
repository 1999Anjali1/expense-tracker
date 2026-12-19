"""Changing the currency updates every amount."""
from playwright.sync_api import Page, expect


def test_currency_change_shows_everywhere(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Settings").click()
    # Wait until the page shows the saved currency, or the late answer could undo the choice
    expect(page.get_by_label("Currency")).to_have_value("QAR")
    page.get_by_label("Currency").select_option("EUR")
    expect(page.get_by_text("Amounts are now shown in EUR.")).to_be_visible()
    page.get_by_role("link", name="Dashboard").click()
    expect(page.get_by_text("EUR 0.00").first).to_be_visible()
