"""Tests for reading receipts: the text rules (fast, no OCR) and the endpoint (with OCR)."""
import io
from datetime import date

import pytest
from PIL import Image, ImageDraw, ImageFont

from app.services import ocr_service
from app.services.ocr_service import amounts, find_date, find_merchant, find_total, parse

TODAY = date(2026, 12, 15)


# ---------- Amounts ----------
@pytest.mark.parametrize("line, expected", [
    ("Milk 2L 12.50", [12.5]),
    ("TOTAL QAR 1,280.00", [1280.0]),
    ("Total 85,00", [85.0]),                       # comma as the decimal mark
    ("Date 14.12.2026 18:42", []),                # a date or a time is not money
    ("Qty 3", []),
    ("CASH 100.00 CHANGE 15.00", [100.0, 15.0]),
])
def test_amounts(line, expected):
    assert amounts(line) == expected


# ---------- Total ----------
def lines(text: str) -> list[str]:
    return [line.strip() for line in text.strip().splitlines()]


def test_grand_total_wins():
    assert find_total(lines("""
        Sub Total 80.00
        Total VAT 4.00
        Grand Total 84.00
        Cash 100.00
    """)) == 84.0


def test_subtotal_vat_and_items_are_not_the_total():
    assert find_total(lines("""
        Subtotal 83.50
        Total Items 3
        Total VAT 0.00
        TOTAL QAR 83.50
        CASH 100.00
        CHANGE 16.50
    """)) == 83.5


def test_total_on_the_next_line():
    assert find_total(lines("""
        Amount Due
        QAR 46.25
    """)) == 46.25


def test_ocr_mistakes_in_the_word_total():
    assert find_total(["T0TAL 19.75"]) == 19.75


def test_without_a_total_line_the_biggest_amount_is_used_but_not_cash():
    assert find_total(lines("""
        Bread 6.00
        Rice 32.00
        Cash 50.00
    """)) == 32.0


def test_no_amount_at_all():
    assert find_total(["Thank you"]) is None


# ---------- Date ----------
@pytest.mark.parametrize("text, expected", [
    ("Date: 09/12/2026 18:42", date(2026, 12, 9)),     # day first, as in Qatar
    ("2026-12-11", date(2026, 12, 11)),
    ("12 Dec 2026", date(2026, 12, 12)),
    ("Dec 3, 2026", date(2026, 12, 3)),
    ("01-DEC-26", date(2026, 12, 1)),
    ("10.12.26", date(2026, 12, 10)),
    ("12/13/2026", date(2026, 12, 13)),               # 13 cannot be a month: month first
    ("Expires 01/01/2030", None),                      # in the future
    ("No date here", None),
])
def test_dates(text, expected):
    assert find_date(text, TODAY) == expected


def test_the_first_date_is_used():
    assert find_date("Printed 14/12/2026\nOrder 10/12/2026", TODAY) == date(2026, 12, 14)


# ---------- Shop name ----------
def test_shop_name_skips_headers_and_numbers():
    assert find_merchant(lines("""
        TAX INVOICE
        Welcome
        4412 2233
        CARREFOUR CITY CENTER
        Tel 4444 1234
    """)) == "Carrefour City Center"


def test_mixed_case_names_are_kept():
    assert find_merchant(["Karak House", "Doha"]) == "Karak House"


def test_parse_puts_it_together():
    found = parse("LULU HYPERMARKET\nDate 13/12/2026\nBread 6.00\nTOTAL 85.00\n", TODAY)
    assert (found["merchant"], found["total"], found["spent_on"]) == (
        "Lulu Hypermarket", 85.0, date(2026, 12, 13))
    assert "TOTAL 85.00" in found["text"]


# ---------- The endpoint ----------
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"


def receipt_photo(rows: list[tuple[str, str]], title="CARREFOUR CITY CENTER") -> bytes:
    try:
        font = ImageFont.truetype(FONT, 24)
    except OSError:
        font = ImageFont.load_default(24)
    image = Image.new("RGB", (620, 120 + 40 * len(rows)), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 30), title, font=font, fill="black")
    for i, (left, right) in enumerate(rows):
        draw.text((40, 90 + 40 * i), left, font=font, fill="black")
        draw.text((460, 90 + 40 * i), right, font=font, fill="black")
    out = io.BytesIO()
    image.save(out, format="JPEG", quality=90)
    return out.getvalue()


def text_pdf(text_lines: list[str]) -> bytes:
    """A tiny real PDF with text in it (like an e-receipt), written by hand."""
    stream = "BT /F1 12 Tf 50 750 Td 16 TL " + " ".join(
        f"({line}) Tj T*" for line in text_lines) + " ET"
    objects = [
        "<< /Type /Catalog /Pages 2 0 R >>",
        "<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R "
        "/Resources << /Font << /F1 5 0 R >> >> >>",
        f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream",
        "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n"
    out += "".join(f"{offset:010d} 00000 n \n" for offset in offsets)
    out += f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n"
    return out.encode()


def read(client, data: bytes, name="r.jpg"):
    return client.post("/api/receipts/read",
                       files={"file": (name, data, "application/octet-stream")})


needs_tesseract = pytest.mark.skipif(not ocr_service.available(),
                                     reason="Tesseract is not installed (brew install tesseract)")


@needs_tesseract
def test_read_a_receipt_photo(client):
    photo = receipt_photo([("Date: 09/12/2026", ""), ("Rice 5kg", "45.75"), ("Oil 1L", "37.75"),
                           ("Sub Total", "83.50"), ("TOTAL QAR", "83.50"), ("CASH", "100.00")])
    response = read(client, photo)
    assert response.status_code == 200, response.text
    found = response.json()
    assert found["merchant"] == "Carrefour City Center"
    assert found["total"] == 83.5
    assert found["spent_on"] == "2026-12-09"
    assert found["category"] == "Food"                 # "carrefour" is a food keyword
    assert client.get("/api/expenses").json() == []     # nothing was saved


@needs_tesseract
def test_category_is_learned_from_your_expenses(client):
    client.post("/api/expenses", json={"amount": 5, "category": "Health",
                                       "description": "Carrefour City", "spent_on": "2026-12-01"})
    found = read(client, receipt_photo([("TOTAL", "12.00")])).json()
    assert found["category"] == "Health"


def test_read_an_e_receipt_pdf(client):
    pdf = text_pdf(["Talabat Order", "Order date 12 Dec 2026", "Burger 30.00",
                    "Delivery 5.00", "Grand Total QAR 35.00"])
    found = read(client, pdf, "talabat.pdf").json()
    assert (found["merchant"], found["total"], found["spent_on"]) == (
        "Talabat Order", 35.0, "2026-12-12")
    assert found["category"] == "Food"


@pytest.mark.parametrize("data, code", [
    (b"", 400),
    (b"hello, not a picture", 400),
    (b"%PDF-1.4 broken", 400),
    (b"\xff" * (5 * 1024 * 1024 + 10), 413),
])
def test_bad_files(client, data, code):
    assert read(client, data).status_code == code


def test_without_tesseract_it_says_so(client, monkeypatch):
    monkeypatch.setattr(ocr_service, "available", lambda: False)
    response = read(client, receipt_photo([("TOTAL", "1.00")]))
    assert response.status_code == 503 and "not set up" in response.json()["detail"]


def test_needs_login(anon_client):
    assert read(anon_client, b"x").status_code == 401
