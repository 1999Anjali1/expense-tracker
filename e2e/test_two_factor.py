"""Two-factor login with a real authenticator code (calculated like a phone would)."""
import re
import time

import pyotp
from conftest import log_in
from playwright.sync_api import Page, expect


def fresh_code(secret: str) -> str:
    """The NEXT 30-second code: each code works only once, and the setup used the current one."""
    return pyotp.TOTP(secret).at(time.time() + 30)


def test_turn_on_two_factor_and_log_in_with_a_code(user_page: Page):
    page = user_page
    email = page.get_by_role("banner").get_by_role("link", name="@").locator("span").last.inner_text().strip()

    # Turn it on: read the key under the QR code, as a person would type it into the app
    page.get_by_role("link", name="Settings").click()
    page.get_by_role("button", name="Turn on two-factor login").click()
    expect(page.get_by_alt_text("QR code for the authenticator app")).to_be_visible()
    secret = page.locator("code.key").inner_text()
    page.get_by_label("Code from the app").fill(pyotp.TOTP(secret).now())
    page.get_by_role("button", name="Confirm").click()
    expect(page.get_by_text("Save these backup codes now.")).to_be_visible()
    backup_code = page.locator(".codes code").first.inner_text()
    expect(page.get_by_text("On ✓")).to_be_visible()

    # Log out; the password alone now leads to the code step
    page.get_by_role("button", name="Log out", exact=True).click()
    log_in(page, email)
    expect(page.get_by_text("Two-factor login is on.")).to_be_visible()
    page.get_by_label("Code").fill("000000")
    page.get_by_role("button", name="Verify").click()
    expect(page.get_by_text("That code is not right")).to_be_visible()

    page.get_by_label("Code").fill(fresh_code(secret))
    page.get_by_role("button", name="Verify").click()
    expect(page).to_have_url("/dashboard")

    # A backup code works too (once)
    page.get_by_role("button", name="Log out", exact=True).click()
    log_in(page, email)
    page.get_by_label("Code").fill(backup_code)
    page.get_by_role("button", name="Verify").click()
    expect(page).to_have_url(re.compile("/dashboard"))
