"""Your own categories: add one, use it, rename it (expenses follow), delete it (expenses move)."""
from playwright.sync_api import Page, expect


def test_add_rename_and_delete_a_category(user_page: Page):
    page = user_page

    # 1. Add "Kids school" with the 🎒 icon
    page.get_by_role("link", name="Categories").click()
    page.get_by_label("Name").fill("Kids school")
    page.get_by_role("button", name="🎒").click()
    page.get_by_role("button", name="Add category").click()
    expect(page.get_by_role("status")).to_contain_text('Category "Kids school" added')
    item = page.locator("li", has_text="Kids school")
    expect(item).to_contain_text("0 expenses")

    # 2. Use it for an expense
    page.get_by_role("link", name="Expenses").click()
    page.get_by_role("button", name="Add expense", exact=True).click()
    form = page.locator("app-expense-form")
    form.get_by_label("Amount").fill("900")
    form.get_by_label("Category").select_option("Kids school")
    form.get_by_label("Description", exact=True).fill("School fees")
    form.get_by_role("button", name="Add").click()
    expect(form).to_be_hidden()
    row = page.get_by_role("row", name="School fees")
    expect(row).to_contain_text("🎒 Kids school")

    # 3. Rename it: the expense follows
    page.get_by_role("link", name="Categories").click()
    page.locator("li", has_text="Kids school").get_by_role("button", name="Edit").click()
    page.get_by_label("Name").fill("School")
    page.get_by_role("button", name="Save").click()
    expect(page.get_by_role("status")).to_contain_text('Renamed to "School"')
    page.get_by_role("link", name="Expenses").click()
    expect(page.get_by_role("row", name="School fees")).to_contain_text("🎒 School")

    # 4. Delete it and move its expense to Food
    page.get_by_role("link", name="Categories").click()
    page.locator("li", has_text="School").get_by_role("button", name="Delete").click()
    confirm = page.get_by_role("group", name="Delete School")
    confirm.get_by_label("Move its 1 expense to").select_option("Food")
    confirm.get_by_role("button", name="Delete").click()
    expect(page.get_by_role("status")).to_contain_text("1 expense(s) moved to Food")
    page.get_by_role("link", name="Expenses").click()
    expect(page.get_by_role("row", name="School fees")).to_contain_text("Food")
