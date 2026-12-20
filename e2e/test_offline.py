"""Installable app and offline use: the service worker, saved data, and expenses added offline."""
from playwright.sync_api import Page, expect

from conftest import PASSWORD


def wait_for_service_worker(page: Page) -> None:
    """The worker installs in the background; reload once so it controls the page."""
    page.wait_for_function("navigator.serviceWorker && navigator.serviceWorker.ready.then(() => true)",
                           timeout=40_000)
    page.reload()
    page.wait_for_function("!!navigator.serviceWorker.controller", timeout=20_000)


def test_the_app_can_be_installed(page: Page):
    page.goto("/login")
    manifest = page.locator("link[rel=manifest]").get_attribute("href")
    response = page.request.get(f"/{manifest}")
    assert response.ok
    data = response.json()
    assert data["name"] == "Smart Expense Tracker"
    assert data["display"] == "standalone"
    sizes = {icon["sizes"] for icon in data["icons"]}
    assert {"192x192", "512x512"} <= sizes
    for icon in data["icons"]:
        assert page.request.get(f"/{icon['src']}").ok


def test_works_offline_and_sends_expenses_later(user_page: Page):
    page = user_page
    form = page.locator("app-expense-form")
    form.get_by_label("Amount").fill("41.00")
    form.get_by_label("Description", exact=True).fill("Bought online")
    form.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_role("cell", name="Bought online")).to_be_visible()
    wait_for_service_worker(page)
    expect(page.get_by_role("cell", name="Bought online")).to_be_visible()   # now saved by the worker

    # --- No network: the app still opens, logged in, with the saved data
    page.context.set_offline(True)
    page.reload()
    expect(page.get_by_text("You are offline")).to_be_visible()
    expect(page).to_have_url("/dashboard")
    expect(page.get_by_role("cell", name="Bought online")).to_be_visible()

    # --- Add an expense offline: kept on the device
    form.get_by_label("Amount").fill("12.50")
    form.get_by_label("Description", exact=True).fill("Offline coffee")
    form.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_text("No network: the expense is kept on this device")).to_be_visible()
    expect(page.get_by_text("1 expense(s) waiting to be sent")).to_be_visible()

    # --- Network back: logged in again and the expense is sent by itself
    page.context.set_offline(False)
    expect(page.get_by_text("1 expense(s) saved while offline were sent.")).to_be_visible(timeout=20_000)
    expect(page.get_by_text("waiting to be sent")).to_be_hidden()
    expect(page.get_by_role("cell", name="Offline coffee")).to_be_visible()
    expect(page.get_by_text("You are offline")).to_be_hidden()


def test_log_out_removes_the_offline_copy(page: Page, new_user):
    email = new_user()
    page.goto("/login")
    page.get_by_label("Email").fill(email)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button", name="Log in").click()
    expect(page).to_have_url("/dashboard")
    wait_for_service_worker(page)
    expect(page.get_by_role("heading", name="Add expense")).to_be_visible()

    page.get_by_role("button", name="Log out").click()
    expect(page).to_have_url("/login")
    assert page.evaluate("localStorage.getItem('offline-profile')") is None
    # The saved copies are emptied in the background right after logging out: wait for it
    page.wait_for_function("""async () => {
        let count = 0;
        for (const name of await caches.keys()) {
            if (name.includes('saved-data')) count += (await (await caches.open(name)).keys()).length;
        }
        return count === 0;
    }""", timeout=5_000)

    # Offline, the next person sees the login page, not the last user's data
    page.context.set_offline(True)
    page.goto("/dashboard")
    expect(page).to_have_url("/login")
