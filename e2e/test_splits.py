"""Split one receipt across categories, then edit and delete it."""
from playwright.sync_api import Page, expect

from conftest import confirm


def test_split_a_receipt(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Expenses").click()
    page.get_by_role("button", name="Split a receipt", exact=True).click()

    page.get_by_label("Receipt total").fill("500")
    page.get_by_label("Description").fill("Lulu weekly shop")
    page.get_by_label("Category of line 1").select_option("Food")
    page.get_by_label("Amount of line 1").fill("300")
    page.get_by_label("Category of line 2").select_option("Shopping")
    page.get_by_label("Amount of line 2").fill("150")
    expect(page.get_by_role("status")).to_contain_text("50.00 of the receipt is not in a line yet")

    page.get_by_role("button", name="+ Add a line").click()          # gets the 50 that is left
    page.get_by_label("Category of line 3").select_option("Health")
    expect(page.get_by_role("status")).to_contain_text("The lines add up to the receipt total")
    page.get_by_role("button", name="Save split receipt").click()
    expect(page.get_by_text('Saved "Lulu weekly shop" as 3 expenses.')).to_be_visible()

    rows = page.get_by_role("row", name="Lulu weekly shop")
    expect(rows).to_have_count(3)
    expect(rows.filter(has_text="Health")).to_contain_text("50.00")
    expect(rows.first).to_contain_text("split")

    # Edit: opens the whole receipt; move 20 from Food to Health
    rows.filter(has_text="Food").get_by_role("button", name="Edit").click()
    expect(page.get_by_label("Receipt total")).to_have_value("500")
    page.get_by_label("Amount of line 1").fill("280")
    page.get_by_role("button", name="Add the rest").nth(2).click()   # the 20 goes to Health
    page.get_by_role("button", name="Save split").click()
    expect(page.get_by_text('Updated "Lulu weekly shop" as 3 expenses.')).to_be_visible()
    expect(rows.filter(has_text="Health")).to_contain_text("70.00")

    # Delete: the whole receipt goes
    rows.filter(has_text="Shopping").get_by_role("button", name="Delete").click()
    confirm(page)
    expect(page.get_by_role("row", name="Lulu weekly shop")).to_have_count(0)
