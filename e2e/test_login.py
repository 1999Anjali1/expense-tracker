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


def test_too_many_wrong_passwords_locks_the_account_for_a_while(page: Page,
                                                                new_user: Callable[[], str]):
    email = new_user()
    for _ in range(5):
        log_in(page, email, "not-my-password")
        expect(page.get_by_text("Wrong email or password")).to_be_visible()
    log_in(page, email, PASSWORD)                    # even the right password has to wait
    expect(page.get_by_text("Too many failed attempts. Try again in 15 minutes.")).to_be_visible()
    expect(page).to_have_url(re.compile("/login"))


def test_try_the_demo_with_one_click(page: Page):
    page.goto("/login")
    page.get_by_role("button", name="Open the demo").click()
    expect(page).to_have_url("/dashboard")
    expect(page.get_by_text("Left to spend")).to_be_visible()


def test_the_page_may_only_run_its_own_code(page: Page):
    """The security headers must not block the app, and must block injected code."""
    problems: list[str] = []
    page.on("console", lambda m: problems.append(m.text) if "Content Security" in m.text else None)
    log_in(page, *DEMO)
    expect(page).to_have_url("/dashboard")
    for path in ("/dashboard", "/reports", "/settings", "/sms"):
        page.goto(path)
        expect(page.get_by_role("button", name="Log out", exact=True)).to_be_visible()
    assert problems == []
    page.evaluate("""() => { const s = document.createElement('script');
                             s.textContent = 'window.injected = true'; document.body.append(s); }""")
    assert page.evaluate("window.injected") is None


def test_the_demo_says_that_it_is_shared(page: Page, new_user: Callable[[], str]):
    notice = page.get_by_text("You are in the demo.")
    log_in(page, *DEMO)
    expect(page).to_have_url("/dashboard")
    expect(notice).to_be_visible()
    page.get_by_role("button", name="Create your own account").click()
    expect(page).to_have_url("/register")
    expect(notice).to_be_hidden()
    log_in(page, new_user())                         # a real account: empty, and no notice
    expect(page).to_have_url("/dashboard")
    expect(page.get_by_text("No expenses this month.").first).to_be_visible()
    expect(notice).to_be_hidden()
