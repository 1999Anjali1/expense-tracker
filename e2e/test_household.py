"""Two people share a household: invite, join, split a cost, settle up."""
from collections.abc import Callable

from conftest import log_in
from playwright.sync_api import Browser, Page, expect


def test_invite_split_and_settle_up(page: Page, browser: Browser, base_url: str,
                                    new_user: Callable[[], str]):
    owner_email, partner_email = new_user(), new_user()

    # 1. The owner creates the household and invites the partner
    log_in(page, owner_email)
    page.get_by_role("link", name="Household").click()
    page.get_by_placeholder("e.g. Our home").fill("E2E home")
    page.get_by_role("button", name="Create").click()
    page.get_by_placeholder("Invite by email").fill(partner_email)
    page.get_by_role("button", name="Send invite").click()
    link = page.get_by_label("Invite link").input_value()

    # 2. The partner opens the link in their own browser and joins
    partner = browser.new_context(base_url=base_url).new_page()
    log_in(partner, partner_email)
    expect(partner).to_have_url("/dashboard")
    partner.goto(link)
    partner.get_by_role("button", name="Join E2E home").click()
    expect(partner).to_have_url("/household")

    # 3. The owner pays 300 for groceries, split between both
    page.reload()
    page.get_by_placeholder("Amount").fill("300")
    page.get_by_placeholder("e.g. Groceries at Lulu").fill("Groceries")
    page.get_by_role("button", name="Add shared expense").click()
    expect(page.get_by_text("are owed QAR 150.00")).to_be_visible()

    # 4. The partner owes 150 and settles up
    partner.reload()
    expect(partner.get_by_text("owe QAR 150.00")).to_be_visible()
    partner.once("dialog", lambda dialog: dialog.accept())
    partner.get_by_role("button", name="I paid this").click()
    expect(partner.get_by_text("Everyone is settled up.")).to_be_visible()
    partner.context.close()
