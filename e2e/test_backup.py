"""Download a full backup, lose the data, and get it back from the file."""
import json

from playwright.sync_api import Page, expect

from conftest import PASSWORD


def test_backup_and_restore(user_page: Page, tmp_path):
    page = user_page
    page.get_by_role("link", name="Expenses").click()
    page.get_by_role("button", name="+ Add expense").click()
    form = page.locator("app-expense-form")
    form.get_by_label("Amount").fill("42")
    form.get_by_placeholder("Description").fill("Keep me safe")
    form.get_by_role("button", name="Add").click()
    expect(page.get_by_role("row", name="Keep me safe")).to_be_visible()

    # 1. Download the backup
    page.get_by_role("link", name="Settings").click()
    section = page.get_by_role("region", name="Backup")
    with page.expect_download() as info:
        section.get_by_role("button", name="⬇ Download backup").click()
    path = tmp_path / "backup.json"
    info.value.save_as(path)
    data = json.loads(path.read_text())
    assert [e["description"] for e in data["expenses"]] == ["Keep me safe"]

    # 2. Lose the expense
    page.get_by_role("link", name="Expenses").click()
    page.once("dialog", lambda dialog: dialog.accept())
    page.get_by_role("row", name="Keep me safe").get_by_role("button", name="Delete").click()
    expect(page.get_by_role("row", name="Keep me safe")).to_have_count(0)

    # 3. Restore it from the file
    page.get_by_role("link", name="Settings").click()
    section.get_by_label("Backup file").set_input_files(path)
    section.get_by_label("Password to restore").fill(PASSWORD)
    restore = section.get_by_role("button", name="Restore backup")
    expect(restore).to_be_disabled()                       # not until the box is ticked
    section.get_by_label("I understand my current data will be replaced").check()
    restore.click()
    expect(section.get_by_role("status")).to_contain_text("Restored 1 expenses")

    page.get_by_role("link", name="Expenses").click()
    expect(page.get_by_role("row", name="Keep me safe")).to_be_visible()
