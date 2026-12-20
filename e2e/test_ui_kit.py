"""The shared UI components (/ui page) in a real browser."""
from playwright.sync_api import Page, expect


def test_confirm_dialog_and_form_fields(page: Page):
    page.goto("/ui")
    expect(page.get_by_role("heading", name="UI components")).to_be_visible()

    # Icon button -> confirm dialog: Cancel, Esc and Delete
    page.get_by_role("button", name="Delete", exact=True).last.click()
    dialog = page.get_by_role("dialog", name='Delete "Karak tea"?')
    # The <dialog> element itself: it must really close, or it blocks every click on the page
    dialog_element = page.locator("app-confirm-dialog dialog")
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="Cancel").click()
    expect(dialog_element).to_be_hidden()
    expect(page.get_by_text("You chose Cancel")).to_be_visible()

    page.get_by_role("button", name="Delete", exact=True).last.click()
    expect(dialog).to_be_visible()          # Esc only means something once the dialog is open
    page.keyboard.press("Escape")
    expect(dialog_element).to_be_hidden()

    page.get_by_role("button", name="Delete", exact=True).last.click()
    expect(dialog).to_be_visible()
    dialog.get_by_role("button", name="Delete").click()
    expect(dialog_element).to_be_hidden()
    expect(page.get_by_text("You chose Delete")).to_be_visible()

    # Fields are found by their label, and feed the Angular form
    page.get_by_label("Description", exact=True).fill("Taxi")
    page.get_by_label("Account").select_option(label="Cash")
    page.get_by_label("Search description...").fill("lulu")
    form_value = page.locator("pre")
    expect(form_value).to_contain_text('"description": "Taxi"')
    expect(form_value).to_contain_text('"account_id": 1')
    page.get_by_role("button", name="Clear search").click()
    expect(form_value).to_contain_text('"search": ""')
