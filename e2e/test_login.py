"""Logging in and out, sessions, and protected pages."""
import re
import uuid
from collections.abc import Callable

from conftest import DEMO, PASSWORD, log_in
from playwright.sync_api import Page, expect


def test_demo_user_sees_the_dashboard(page: Page):
    log_in(page, *DEMO)
    expect(page).to_have_url("/dashboard")
    expect(page.get_by_text("demo@example.com")).to_be_visible()
    expect(page.get_by_role("link", name="Expenses")).to_be_visible()


def test_wrong_password_shows_an_error(page: Page):
    log_in(page, DEMO[0], "not-the-password")
    expect(page.get_by_text("Wrong email or password")).to_be_visible()
    expect(page).to_have_url(re.compile("/login"))


def test_register_a_new_account(page: Page):
    page.goto("/register")
    page.get_by_label("Email").fill(f"e2e-new-{uuid.uuid4().hex[:8]}@example.com")
    page.locator("input[formcontrolname=password]").fill(PASSWORD)
    page.locator("input[formcontrolname=confirm]").fill(PASSWORD)
    page.get_by_role("button", name=re.compile("Create")).click()
    expect(page).to_have_url("/dashboard")


def test_still_logged_in_after_reload(user_page: Page):
    """The access token lives only in memory; the refresh cookie restores the session."""
    user_page.reload()
    expect(user_page).to_have_url("/dashboard")
    expect(user_page.get_by_role("button", name="Log out")).to_be_visible()


def test_log_out(user_page: Page):
    user_page.get_by_role("button", name="Log out").click()
    expect(user_page).to_have_url(re.compile("/login"))
    user_page.goto("/expenses")
    expect(user_page).to_have_url(re.compile("/login"))


def test_after_login_you_go_back_to_the_page_you_wanted(page: Page, new_user: Callable[[], str]):
    page.goto("/reports")
    expect(page).to_have_url(re.compile(r"/login\?returnUrl=%2Freports"))
    email = new_user()
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(page).to_have_url("/reports")
