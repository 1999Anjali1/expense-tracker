"""The loan planner: add loans, see the debt-free date, and what extra money saves."""
from playwright.sync_api import Page, expect


def add_loan(page: Page, name: str, balance: str, rate: str, payment: str) -> None:
    page.get_by_label("Name").fill(name)
    page.get_by_label("Still owed", exact=True).fill(balance)
    page.get_by_label("Interest rate (% a year)").fill(rate)
    page.get_by_label("Monthly payment").fill(payment)
    page.get_by_role("button", name="Add loan").click()
    expect(page.get_by_role("status")).to_contain_text(f'Added "{name}"')


def test_plan_to_be_debt_free(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Loans").click()
    add_loan(page, "Car loan", "40000", "6.5", "1200")
    add_loan(page, "Credit card", "8000", "24", "400")
    your_loans = page.get_by_role("region", name="Your loans")
    expect(your_loans.get_by_role("row", name="Credit card")).to_contain_text("2 years")

    plan = page.get_by_role("region", name="Payoff plan")
    expect(plan).to_contain_text("Debt-free in")
    page.get_by_label("Extra money per month").fill("500")
    expect(plan).to_contain_text("Avalanche: highest rate first")
    expect(plan).to_contain_text("saving")
    best = plan.locator("tr.best")
    expect(best).to_contain_text("Avalanche")
    expect(best).to_contain_text("Credit card → Car loan")

    # A payment that does not even cover the interest is flagged
    add_loan(page, "Old card", "10000", "24", "150")
    expect(your_loans.get_by_role("row", name="Old card")).to_contain_text("never")
