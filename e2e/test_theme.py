"""Dark mode: the header button, remembered after a reload, and the device setting."""
from playwright.sync_api import Browser, Page, expect


def test_switch_to_dark_and_back(user_page: Page):
    page = user_page
    html = page.locator("html")
    expect(html).to_have_attribute("data-theme", "light")       # the test browser is light
    page.get_by_role("button", name="Use dark theme").click()
    expect(html).to_have_attribute("data-theme", "dark")
    page.reload()                                              # remembered on this device
    expect(html).to_have_attribute("data-theme", "dark")
    page.get_by_role("link", name="Settings").click()
    expect(page.get_by_label("🌙 Dark")).to_be_checked()
    page.get_by_label("☀️ Light").check()
    expect(html).to_have_attribute("data-theme", "light")


def test_follows_the_device_setting(browser: Browser, base_url: str):
    context = browser.new_context(base_url=base_url, color_scheme="dark")
    page = context.new_page()
    page.goto("/login")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    expect(page.get_by_role("button", name="Use light theme")).to_be_visible()
    context.close()
