"""Scan a receipt photo: the form is filled in from it, and the photo is attached on save."""
import io
import shutil

import pytest
from PIL import Image, ImageDraw, ImageFont
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.skipif(shutil.which("tesseract") is None,
                                reason="Tesseract is not installed (brew install tesseract)")


def receipt_photo() -> bytes:
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", 24)
    except OSError:
        font = ImageFont.load_default(24)
    rows = [("CARREFOUR CITY CENTER", ""), ("Date: 09/12/2026", ""), ("Rice 5kg", "45.75"),
            ("Olive oil", "37.75"), ("Sub Total", "83.50"), ("TOTAL QAR", "83.50"),
            ("CASH", "100.00"), ("CHANGE", "16.50")]
    image = Image.new("RGB", (620, 60 + 40 * len(rows)), "white")
    draw = ImageDraw.Draw(image)
    for i, (left, right) in enumerate(rows):
        draw.text((40, 30 + 40 * i), left, font=font, fill="black")
        draw.text((460, 30 + 40 * i), right, font=font, fill="black")
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=90)
    return out.getvalue()


def test_scan_a_receipt_photo(user_page: Page):
    page = user_page
    page.get_by_role("link", name="Expenses").click()
    page.get_by_label("Scan a receipt").set_input_files(
        files=[{"name": "carrefour.jpg", "mimeType": "image/jpeg", "buffer": receipt_photo()}])

    expect(page.get_by_role("heading", name="Add expense from a receipt")).to_be_visible(
        timeout=30_000)                                   # OCR takes a few seconds
    expect(page.get_by_role("note")).to_contain_text("Please check them")
    form = page.locator("app-expense-form")
    expect(form.get_by_label("Amount")).to_have_value("83.5")
    expect(form.get_by_label("Description", exact=True)).to_have_value("Carrefour City Center")
    expect(form.get_by_label("Date")).to_have_value("2026-12-09")
    expect(form.get_by_label("Category")).to_have_value("Food")

    form.get_by_role("button", name="Add").click()
    expect(page.get_by_text("with its receipt.")).to_be_visible()
    row = page.get_by_role("row", name="Carrefour City Center")
    expect(row.get_by_role("button", name="View receipt of Carrefour City Center")).to_be_visible()
