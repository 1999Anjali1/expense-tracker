"""Importing a bank statement, and downloading a CSV report."""
from pathlib import Path

from playwright.sync_api import Page, expect

SAMPLE = Path(__file__).parent.parent / "frontend" / "public" / "sample-bank-statement.csv"


def test_import_a_bank_statement_twice(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Import").click()
    page.get_by_label("Bank statement CSV file").set_input_files(SAMPLE)
    expect(page.get_by_text("10 expense(s) found")).to_be_visible()

    page.get_by_role("button", name="Import 10 expense(s)").click()
    expect(page.get_by_text("10 expenses imported.")).to_be_visible()

    # the same file again: everything is recognised as already saved
    page.get_by_label("Bank statement CSV file").set_input_files(SAMPLE)
    expect(page.get_by_text("10 already saved (unticked)")).to_be_visible()


def test_download_expenses_as_csv(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Reports").click()
    with page.expect_download() as info:
        page.get_by_role("button", name="Download CSV").click()
    download = info.value
    assert download.suggested_filename.startswith("expenses_")
    first_line = Path(download.path()).read_text(encoding="utf-8-sig").splitlines()[0]
    assert first_line == "Date,Category,Description,Amount (QAR)"
