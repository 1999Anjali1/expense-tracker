"""Bank SMS: a phone sends an SMS with its key, paste by hand, remove spam, edit the reason."""
from playwright.sync_api import Page, expect

from conftest import confirm

CBQ = ("Debit Card **0286\nwas used for QAR 20.12\nat Talabat QFC LLC\nat 18:14\n19-Dec-26\n"
       "Balance: QAR 1,109.75\nEnquiry 44490000")
OTP = "Your OTP for the transaction of QAR 250.00 at Amazon is 482913. Do not share it."


def test_phone_sends_an_sms_and_it_becomes_an_expense(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Bank SMS").click()
    page.get_by_role("button", name="Make a phone key").click()
    key = page.locator("code").nth(1).inner_text()
    url = page.locator("code").first.inner_text()
    assert key.startswith("sms_") and url.endswith("/api/sms/inbox")

    # What the iPhone Shortcut / Android MacroDroid does: send the SMS with the key
    response = page.request.post(url, data={"text": CBQ}, headers={"X-SMS-Key": key})
    assert response.ok and response.json()["status"] == "added"

    page.reload()
    item = page.get_by_role("listitem", name="Talabat")
    expect(item).to_contain_text("QAR 20.12")
    expect(item).to_contain_text("••0286")
    expect(page.get_by_text("Last SMS received")).to_be_visible()
    item.get_by_text("Original SMS").click()
    expect(item).not_to_contain_text("1,109.75")             # balance hidden

    # It is a real expense, marked as from SMS
    page.get_by_role("link", name="Expenses", exact=True).click()
    row = page.get_by_role("row", name="Talabat")
    expect(row).to_contain_text("QAR 20.12")
    expect(row.get_by_text("SMS")).to_be_visible()


def test_paste_edit_reason_and_remove_spam(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Bank SMS").click()

    page.get_by_label("SMS text").fill(OTP)
    page.get_by_role("button", name="Read it").click()
    expect(page.get_by_role("status").filter(has_text="One-time password")).to_be_visible()
    expect(page.get_by_role("tab", name="Ignored")).to_have_attribute("aria-selected", "true")

    page.get_by_label("SMS text").fill(CBQ)
    page.get_by_role("button", name="Read it").click()
    expect(page.get_by_text("Added: QAR 20.12 at Talabat.")).to_be_visible()

    item = page.get_by_role("listitem", name="Talabat")
    item.get_by_role("button", name="Edit reason").click()
    item.get_by_label("Reason", exact=True).fill("Team lunch")
    item.get_by_label("Category").select_option(label="Other")
    item.get_by_role("button", name="Save").click()
    expect(page.get_by_text("Saved. Talabat will get this category next time.")).to_be_visible()
    expect(item).to_contain_text("Team lunch")

    item.get_by_role("button", name="Remove").click()
    confirm(page, "Remove")
    expect(page.get_by_role("listitem", name="Talabat")).to_be_hidden()
    page.get_by_role("tab", name="Removed").click()
    expect(page.get_by_role("button", name="Add again")).to_be_visible()

    page.get_by_role("link", name="Expenses", exact=True).click()
    expect(page.get_by_role("row", name="Team lunch")).to_be_hidden()


def test_paste_works_in_arabic_too(user_page: Page):
    page = user_page
    page.get_by_role("button", name="التبديل إلى العربية").click()
    page.get_by_role("link", name="رسائل البنك").click()
    page.get_by_label("نص الرسالة").fill(OTP)
    page.get_by_role("button", name="اقرأها").click()
    expect(page.get_by_text("رمز تحقق لمرة واحدة").first).to_be_visible()
