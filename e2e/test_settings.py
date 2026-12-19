"""Changing the currency updates every amount."""
from playwright.sync_api import Page, expect


def test_currency_change_shows_everywhere(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Settings").click()
    # Wait for the Settings page itself: on a slow machine the old page (the Dashboard, which
    # has a currency box in its expense form) can still be on screen for a moment
    expect(page.get_by_role("heading", name="Settings")).to_be_visible()
    currency = page.get_by_label("Your currency")
    expect(currency).to_have_value("QAR")
    currency.select_option("EUR")
    expect(page.get_by_text("Amounts are now shown in EUR.")).to_be_visible()
    page.get_by_role("link", name="Dashboard").click()
    expect(page.get_by_text("EUR 0.00").first).to_be_visible()
