"""The public privacy and account-deletion pages, and the Install app button."""
import re

from conftest import PASSWORD
from playwright.sync_api import Browser, Page, expect

# What Chrome sends when the app can be installed (a test browser never sends it by itself)
OFFER = """(outcome) => {
  const event = new Event('beforeinstallprompt', { cancelable: true });
  event.prompt = async () => { window.prompted = true; };
  event.userChoice = Promise.resolve({ outcome });
  window.dispatchEvent(event);
}"""


def test_privacy_is_open_to_everybody(page: Page):
    page.goto("/login")
    page.get_by_role("link", name="Privacy policy").click()
    expect(page).to_have_url("/privacy")
    expect(page.get_by_role("heading", name="Privacy policy")).to_be_visible()
    expect(page.get_by_role("heading", name="Bank SMS")).to_be_visible()
    page.reload()                                       # the address also works by itself
    page.get_by_role("link", name="How to delete your account").click()
    expect(page).to_have_url("/delete-account")
    page.get_by_role("button", name="التبديل إلى العربية").click()
    expect(page.get_by_role("heading", name="ما الذي يُحذف")).to_be_visible()


def test_delete_page_leads_through_the_login_to_the_right_place(page: Page, new_user):
    email = new_user()
    page.goto("/delete-account")
    page.get_by_role("link", name="Log in to delete my account").click()
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(page).to_have_url("/settings#delete-account")
    zone = page.locator("#delete-account")
    expect(zone).to_be_in_viewport()

    zone.get_by_label("Your password").fill(PASSWORD)
    zone.locator("input[formcontrolname=confirmText]").fill("DELETE")
    page.once("dialog", lambda dialog: dialog.accept())      # "Are you sure?"
    zone.get_by_role("button", name="Delete my account").click()
    expect(page).to_have_url(re.compile("/login"))
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(page.get_by_text("Wrong email or password")).to_be_visible()


def test_install_button_appears_when_the_browser_allows_it(page: Page):
    page.goto("/login")
    button = page.get_by_role("button", name="Install app")
    expect(button).to_have_count(0)                     # no button that does nothing
    page.evaluate(OFFER, "accepted")
    button.click()
    expect(button).to_have_count(0)
    assert page.evaluate("window.prompted") is True


def test_settings_explain_how_to_install(user_page: Page):
    user_page.goto("/settings")
    card = user_page.get_by_role("region", name="Install the app")
    expect(card.get_by_text("Open the menu of your browser")).to_be_visible()
    user_page.evaluate(OFFER, "accepted")
    card.get_by_role("button", name="Install app").click()
    expect(card.get_by_text("The app is installed on this device.")).to_be_visible()


def test_iphone_gets_the_steps(browser: Browser, base_url: str):
    context = browser.new_context(base_url=base_url, user_agent=(
        "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 "
        "(KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1"))
    page = context.new_page()
    page.goto("/login")
    expect(page.get_by_text("Add to Home Screen")).to_be_visible()
    context.close()
