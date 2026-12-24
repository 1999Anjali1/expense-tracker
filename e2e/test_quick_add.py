"""Quick add: an expense from the keypad sheet in a few taps, then Undo."""
from playwright.sync_api import Page, expect


def test_quick_add_with_the_keypad_and_undo(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Expenses").click()

    page.get_by_role("button", name="Quick add").click()
    sheet = page.get_by_role("dialog", name="Quick add")
    expect(sheet).to_be_visible()

    # Adding nothing is not allowed
    sheet.get_by_role("button", name="Add", exact=True).click()
    expect(sheet.get_by_role("alert")).to_have_text("Type an amount first.")

    # 25.50 on the keypad; a wrong key is fixed with "delete one digit"
    for key in ["2", "5", "9"]:
        sheet.get_by_role("button", name=key, exact=True).click()
    sheet.get_by_role("button", name="Delete one digit").click()
    sheet.get_by_role("button", name="Decimal point").click()
    sheet.get_by_role("button", name="5", exact=True).click()
    expect(sheet.get_by_label("Amount")).to_contain_text("25.5")

    sheet.get_by_role("radio", name="Transport").click()
    sheet.get_by_role("button", name="Yesterday").click()
    sheet.get_by_label("What for? (optional)").fill("Karwa to the office")
    sheet.get_by_role("button", name="Add", exact=True).click()

    # The sheet closes, a message offers Undo, and the list shows the new expense right away
    expect(sheet).to_be_hidden()
    expect(page.get_by_role("status").filter(has_text="Added QAR 25.5 · Transport")).to_be_visible()
    row = page.get_by_role("row", name="Karwa to the office")
    expect(row).to_contain_text("25.50")
    expect(row).to_contain_text("Transport")

    page.get_by_role("button", name="Undo").click()
    expect(page.get_by_role("status").filter(has_text="Undone")).to_be_visible()
    expect(row).to_be_hidden()


def test_quick_add_remembers_the_category_and_types_from_the_keyboard(user_page: Page):
    page = user_page
    page.get_by_role("button", name="Quick add").click()
    sheet = page.get_by_role("dialog", name="Quick add")
    sheet.get_by_role("radio", name="Health").click()
    sheet.get_by_role("radio", name="Health").press("4")  # typing works without tapping the keypad
    page.keyboard.press("0")
    page.keyboard.press("Enter")
    expect(sheet).to_be_hidden()
    expect(page.get_by_role("status").filter(has_text="Added QAR 40 · Health")).to_be_visible()

    # Next time the last category is already picked
    page.get_by_role("button", name="Quick add").click()
    expect(sheet.get_by_role("radio", name="Health")).to_be_checked()
    page.keyboard.press("Escape")
    expect(sheet).to_be_hidden()
