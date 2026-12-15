"""Read a receipt: shop name, total and date, from a photo (OCR) or an e-receipt PDF.

1. Get the text: a photo goes through Tesseract (free OCR that runs on our own server, so
   receipts are never sent to another company); a PDF's text is read with pypdf.
2. Find the fields in the text (`parse`), with simple rules that are easy to test:
   - total: the amount on a "Grand total / Net total / Amount due" line, else on a "Total"
     line (not "Subtotal" or "Total VAT"), else the biggest amount on the receipt
   - date: the first real date (day/month first, like in Qatar), not in the future
   - shop: the first line near the top that is mostly letters and is not "Tax invoice" etc.
Nothing is saved: the user checks the values in the normal form before saving.
"""
import io
import re
import shutil
import threading
from datetime import date, timedelta

import pytesseract
from PIL import Image, ImageOps, UnidentifiedImageError
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.config import settings
from app.services.receipt_service import (
    MAX_PDF,
    MAX_PIXELS,
    MAX_UPLOAD,
    PHOTO_FORMATS,
    ReceiptError,
)

TEXT_LIMIT = 3000
# OCR needs a lot of memory and CPU: at most 2 at the same time on the small server
_ocr_slots = threading.BoundedSemaphore(2)


class OcrUnavailable(Exception):
    """Tesseract is not installed on this server."""


class OcrBusy(Exception):
    pass


# ---------- 1. Getting the text ----------
def available() -> bool:
    return shutil.which(pytesseract.pytesseract.tesseract_cmd) is not None


def _photo_text(raw: bytes) -> str:
    if not available():
        raise OcrUnavailable
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format not in PHOTO_FORMATS:
                raise ReceiptError("Please choose a photo (JPEG, PNG or WebP) or a PDF")
            if image.width * image.height > MAX_PIXELS:
                raise ReceiptError("This image is too large")
            gray = ImageOps.exif_transpose(image).convert("L")      # right way up, grey
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ReceiptError("This file is not a photo or PDF we can read") from None
    if gray.width < 1200:                         # small text reads better when bigger
        gray = gray.resize((1200, round(gray.height * 1200 / gray.width)), Image.Resampling.LANCZOS)
    gray = ImageOps.autocontrast(gray)
    if not _ocr_slots.acquire(timeout=30):
        raise OcrBusy
    try:
        # --psm 6: "one block of text", so the name and the price stay on one line
        text: str = pytesseract.image_to_string(gray, lang=settings.ocr_languages,
                                                config="--psm 6", timeout=30)
        return text
    except RuntimeError:                          # pytesseract's timeout
        raise ReceiptError("Reading this photo took too long. Try a sharper, closer photo.") \
            from None
    finally:
        _ocr_slots.release()


def _pdf_text(raw: bytes) -> str:
    if len(raw) > MAX_PDF:
        raise ReceiptError("A PDF can be at most 2 MB")
    try:
        reader = PdfReader(io.BytesIO(raw))
        return "\n".join((page.extract_text() or "") for page in reader.pages[:3])
    except (PdfReadError, ValueError, KeyError, TypeError):
        raise ReceiptError("This PDF cannot be read") from None


def extract_text(raw: bytes) -> str:
    if not raw:
        raise ReceiptError("The file is empty")
    if len(raw) > MAX_UPLOAD:
        raise ReceiptError("The file is too big (the limit is 5 MB)")
    return _pdf_text(raw) if raw.startswith(b"%PDF-") else _photo_text(raw)


# ---------- 2. Finding the fields ----------
# 1,280.00 / 85.00 / 12,50 - but not part of a date like 14.12.2026 or a time
MONEY = re.compile(r"(?<![\d.,])(\d{1,3}(?:,\d{3})+|\d+)[.,](\d{2})(?![.,]?\d)")
STRONG_TOTAL = re.compile(
    r"grand\s*t[o0]ta[l1i]|net\s*t[o0]ta[l1i]|t[o0]ta[l1i]\s*(due|amount|payable|to\s*pay)"
    r"|amount\s*(due|payable)|balance\s*due|net\s*amount|الإجمالي|المجموع")
TOTAL = re.compile(r"\bt[o0]ta[l1i]\b")
NOT_TOTAL = re.compile(r"sub\s*-?\s*t[o0]ta[l1i]|t[o0]ta[l1i]\s*(items?|qty|quantity|vat|tax|"
                       r"discount|saving)|(vat|tax)\s*t[o0]ta[l1i]")
PAYMENT_LINE = re.compile(r"cash|tender|change|paid|card\s*no|balance\b(?!\s*due)")

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}
DATE_PATTERNS = [
    (re.compile(r"\b(\d{4})[-/.](\d{1,2})[-/.](\d{1,2})\b"), "ymd"),
    (re.compile(r"\b(\d{1,2})[-/.](\d{1,2})[-/.](\d{4}|\d{2})\b"), "dmy"),
    (re.compile(r"\b(\d{1,2})[\s-]*([a-z]{3})[a-z]*[\s,-]*(\d{4}|\d{2})\b"), "d_mon_y"),
    (re.compile(r"\b([a-z]{3})[a-z]*\s+(\d{1,2}),?\s+(\d{4})\b"), "mon_d_y"),
]

HEADER_JUNK = re.compile(r"receipt|invoice|tax|vat|welcome|tel\b|phone|mob|fax|www|@|\bcr\b|"
                         r"date|time|cashier|order\s*(no|#|id|date)|table|bill\s*no|thank|branch|p\.?o\.?\s*box")


def amounts(line: str) -> list[float]:
    return [float(f"{whole.replace(',', '')}.{cents}") for whole, cents in MONEY.findall(line)]


def _amount_near(lines: list[str], index: int) -> float | None:
    """The amount on this line, or on the next line (OCR often splits "Total" and "85.00")."""
    for line in lines[index:index + 2]:
        found = amounts(line)
        if found:
            return found[-1]
    return None


def find_total(lines: list[str]) -> float | None:
    lower = [line.lower() for line in lines]
    for i, line in enumerate(lower):                         # 1. "Grand total", "Amount due"
        if STRONG_TOTAL.search(line) and not NOT_TOTAL.search(line):
            value = _amount_near(lines, i)
            if value:
                return value
    totals = [_amount_near(lines, i) for i, line in enumerate(lower)   # 2. a plain "Total"
              if TOTAL.search(line) and not NOT_TOTAL.search(line)]
    found = [value for value in totals if value]
    if found:
        return max(found)
    every = [value for i, line in enumerate(lines)                     # 3. the biggest amount
             if not PAYMENT_LINE.search(lower[i]) for value in amounts(line)]
    return max(every) if every else None


def _make_date(day: int, month: int, year: int) -> date | None:
    if year < 100:
        year += 2000
    for d, m in ((day, month), (month, day)):        # day first (Qatar); else month first
        try:
            return date(year, m, d)
        except ValueError:
            continue
    return None


def find_date(text: str, today: date) -> date | None:
    lower = text.lower()
    earliest, latest = today - timedelta(days=5 * 365), today + timedelta(days=1)
    found: list[tuple[int, date]] = []
    for pattern, kind in DATE_PATTERNS:
        for match in pattern.finditer(lower):
            a, b, c = match.groups()
            value: date | None = None
            if kind == "ymd":
                value = _make_date(int(c), int(b), int(a))
            elif kind == "dmy":
                value = _make_date(int(a), int(b), int(c))
            elif kind == "d_mon_y" and b in MONTHS:
                value = _make_date(int(a), MONTHS[b], int(c))
            elif kind == "mon_d_y" and a in MONTHS:
                value = _make_date(int(b), MONTHS[a], int(c))
            if value and earliest <= value <= latest:
                found.append((match.start(), value))
    return min(found)[1] if found else None             # the first one in the text


def find_merchant(lines: list[str]) -> str | None:
    for line in lines[:8]:
        clean = re.sub(r"[^\w&'.\- ]", " ", line, flags=re.UNICODE)
        clean = " ".join(clean.split())
        letters = sum(char.isalpha() for char in clean)
        if letters < 3 or letters < 0.6 * len(clean.replace(" ", "")) or amounts(line):
            continue                     # mostly numbers, or an item with a price
        if HEADER_JUNK.search(clean.lower()):
            continue
        return clean[:40].title() if clean.isupper() else clean[:40]
    return None


def parse(text: str, today: date | None = None) -> dict:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return {
        "merchant": find_merchant(lines),
        "total": find_total(lines),
        "spent_on": find_date(text, today or date.today()),
        "text": "\n".join(lines)[:TEXT_LIMIT],
    }
