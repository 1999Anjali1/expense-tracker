"""Arabic: the whole page turns right-to-left, the menu and forms are in Arabic, and it is remembered."""
from playwright.sync_api import Page, expect


def test_switch_to_arabic_and_back(user_page: Page):
    page = user_page
    html = page.locator("html")
    expect(html).to_have_attribute("dir", "ltr")

    page.get_by_role("button", name="التبديل إلى العربية").click()
    expect(html).to_have_attribute("dir", "rtl")
    expect(html).to_have_attribute("lang", "ar")
    menu = page.get_by_role("navigation", name="القائمة الرئيسية")
    expect(menu.get_by_role("link", name="المصاريف")).to_be_visible()
    expect(page.get_by_role("heading", name="إضافة مصروف")).to_be_visible()

    # Mirrored layout: the menu is now on the right of the page content
    menu_box = menu.bounding_box()
    heading_box = page.get_by_role("heading", name="إضافة مصروف").bounding_box()
    assert menu_box and heading_box and menu_box["x"] > heading_box["x"]

    page.reload()                                              # remembered on this device
    expect(html).to_have_attribute("dir", "rtl")
    expect(page.get_by_role("button", name="Switch to English")).to_be_visible()

    page.get_by_role("button", name="Switch to English").click()
    expect(html).to_have_attribute("dir", "ltr")
    expect(page.get_by_role("navigation", name="Main menu").get_by_role("link", name="Expenses")).to_be_visible()


def test_add_an_expense_in_arabic(user_page: Page):
    page = user_page
    page.get_by_role("button", name="التبديل إلى العربية").click()
    form = page.locator("app-expense-form")
    form.get_by_label("المبلغ", exact=True).fill("12.50")
    form.get_by_label("الوصف", exact=True).fill("قهوة الصباح")
    form.get_by_role("button", name="إضافة", exact=True).click()
    expect(page.get_by_text("تمت إضافة المصروف رقم")).to_be_visible()
    expect(page.get_by_role("cell", name="قهوة الصباح").first).to_be_visible()


def test_login_page_in_arabic(page: Page):
    page.goto("/login")
    page.evaluate("localStorage.setItem('lang', 'ar')")
    page.reload()
    expect(page.locator("html")).to_have_attribute("dir", "rtl")
    expect(page.get_by_role("heading", name="تسجيل الدخول")).to_be_visible()
    expect(page.get_by_label("البريد الإلكتروني")).to_be_visible()
