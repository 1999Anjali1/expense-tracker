"""Arabic: the whole page turns right-to-left, the menu and forms are in Arabic, and it is remembered."""
import re

import pytest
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


@pytest.mark.parametrize(("path", "heading", "text"), [
    ("/income", "الدخل", "إضافة دخل"),
    ("/accounts", "الحسابات", "إضافة حساب"),
    ("/loans", "القروض وخطة السداد", "إضافة قرض أو دين"),
    ("/goals", "أهداف الادخار", "هدف جديد"),
    ("/recurring", "المصاريف المتكررة", "إضافة مصروف متكرر"),
    ("/categories", "الفئات والوسوم", "الفئات الأساسية"),
    ("/reports", "التقارير", "نظرة على السنة"),
    ("/household", "الأسرة المشتركة", "إنشاء أسرة"),
    ("/import", "الاستيراد من بنكك", "1. اختر الملف"),
])
def test_every_page_is_in_arabic(user_page: Page, path: str, heading: str, text: str):
    user_page.evaluate("localStorage.setItem('lang', 'ar')")
    user_page.goto(path)
    main = user_page.get_by_role("main")
    expect(main.get_by_role("heading", name=heading, exact=True)).to_be_visible()
    expect(main.get_by_text(text, exact=True).first).to_be_visible()
    # No English words left (a new account has no names of its own; codes like QAR and CSV stay)
    words = re.findall(r"[A-Za-z]{4,}", main.inner_text())
    assert set(words) <= {"Excel", "Google", "Numbers", "Sheets"}


def test_server_errors_are_in_arabic(page: Page):
    page.goto("/login")
    page.get_by_role("button", name="التبديل إلى العربية").click()
    page.get_by_label("البريد الإلكتروني").fill("nobody@example.com")
    page.get_by_label("كلمة المرور").fill("wrong-password")
    page.get_by_role("button", name="تسجيل الدخول").click()
    expect(page.get_by_text("البريد الإلكتروني أو كلمة المرور غير صحيحة")).to_be_visible()
