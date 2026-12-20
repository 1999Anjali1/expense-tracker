"""Tags: add them to expenses, filter by clicking one, see totals, rename."""
from playwright.sync_api import Page, expect


def add_expense(page: Page, amount: str, description: str, tags: str) -> None:
    page.get_by_role("button", name="Add expense", exact=True).click()
    form = page.locator("app-expense-form")
    form.get_by_label("Amount").fill(amount)
    form.get_by_label("Description", exact=True).fill(description)
    form.get_by_label("Tags").fill(tags)
    form.get_by_role("button", name="Add").click()
    expect(form).to_be_hidden()
    expect(page.get_by_role("row", name=description)).to_be_visible()


def test_tag_expenses_filter_and_rename(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Expenses").click()
    add_expense(page, "1200", "Flights to Kochi", "#Trip India, family")
    add_expense(page, "80", "Airport taxi", "trip-india")
    add_expense(page, "20", "Karak", "")

    # The tags are cleaned: "#Trip India" became #trip-india
    flights = page.get_by_role("row", name="Flights to Kochi")
    expect(flights).to_contain_text("#family")
    expect(flights).to_contain_text("#trip-india")

    # Click a tag: only expenses with that tag are shown
    flights.get_by_role("button", name="#trip-india").click()
    expect(page.get_by_text("Tag: #trip-india")).to_be_visible()
    expect(page.get_by_role("row", name="Karak")).to_have_count(0)
    expect(page.get_by_role("row", name="Airport taxi")).to_be_visible()

    # The tags list shows the total, and a tag can be renamed
    page.get_by_role("link", name="Categories").click()
    trip = page.locator("li", has_text="#trip-india")
    expect(trip).to_contain_text("2 expenses")
    expect(trip).to_contain_text("1,280.00")
    trip.get_by_role("button", name="Rename").click()
    page.get_by_label("New name for trip-india").fill("kerala-2027")
    page.get_by_role("button", name="Save").click()
    expect(page.get_by_role("status")).to_contain_text("#trip-india renamed to #kerala-2027")

    # Clicking the tag opens the expenses with it
    page.get_by_role("link", name="#kerala-2027").click()
    expect(page.get_by_text("Tag: #kerala-2027")).to_be_visible()
    expect(page.get_by_role("row", name="Airport taxi")).to_contain_text("#kerala-2027")
    expect(page.get_by_role("row", name="Karak")).to_have_count(0)
