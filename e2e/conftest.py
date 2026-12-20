"""Shared helpers for the browser tests.

Every test that changes data registers its OWN new user, so tests never depend on each
other (or on the order they run in), and the demo data is not touched.
"""
import uuid
from collections.abc import Callable, Iterator

import pytest
from playwright.sync_api import APIRequestContext, Page, Playwright, expect

PASSWORD = "e2e-password-123"
DEMO = ("demo@example.com", "demo12345")

expect.set_options(timeout=10_000)          # a free server can be a little slow


@pytest.fixture(scope="session")
def api(playwright: Playwright, base_url: str) -> Iterator[APIRequestContext]:
    """Talks to the backend directly (no browser), e.g. to create users quickly."""
    context = playwright.request.new_context(base_url=base_url)
    yield context
    context.dispose()


@pytest.fixture
def new_user(api: APIRequestContext) -> Callable[[], str]:
    """Call it to register a brand-new user; returns the email (password is PASSWORD)."""
    def make() -> str:
        email = f"e2e-{uuid.uuid4().hex[:10]}@example.com"
        response = api.post("/api/auth/register", data={"email": email, "password": PASSWORD})
        assert response.ok, response.text()
        return email
    return make


def log_in(page: Page, email: str, password: str = PASSWORD) -> None:
    page.goto("/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Log in").click()


@pytest.fixture
def user_page(page: Page, new_user: Callable[[], str]) -> Page:
    """A browser page already logged in as a fresh user."""
    log_in(page, new_user())
    expect(page).to_have_url("/dashboard")
    return page


def confirm(page: Page, button: str = "Delete") -> None:
    """Answer the app's confirm dialog (it replaced the browser's confirm() box)."""
    dialog = page.locator("app-confirm-dialog dialog")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name=button, exact=True).click()
    expect(dialog).to_be_hidden()
