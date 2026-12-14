"""Receipt photos (and PDFs) for expenses.

What happens to an upload:
- At most 5 MB is read. The file type is decided from the CONTENT, not the name.
- Photos (JPEG, PNG, WebP, also from phones) are turned the right way up, shrunk to at most
  1600 px and saved again as JPEG. Saving again drops all hidden metadata (EXIF), such as the
  GPS location where the photo was taken and the phone model.
- PDFs (e-receipts) are kept as they are, up to 2 MB.
- Each user can store up to 25 MB of receipts.
"""
import io

from PIL import Image, ImageOps, UnidentifiedImageError
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Expense, Receipt

MAX_UPLOAD = 5 * 1024 * 1024
MAX_PDF = 2 * 1024 * 1024
MAX_PER_USER = 25 * 1024 * 1024
MAX_SIDE = 1600
MAX_PIXELS = 50_000_000          # refuse "decompression bombs" (tiny files, huge images)
PHOTO_FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}   # MPO = some phone cameras' JPEG


class ReceiptError(Exception):
    """The file cannot be used (the message is shown to the user)."""


class QuotaExceeded(Exception):
    pass


def _shrink_photo(raw: bytes) -> bytes:
    try:
        with Image.open(io.BytesIO(raw)) as image:
            if image.format not in PHOTO_FORMATS:
                raise ReceiptError("Please choose a photo (JPEG, PNG or WebP) or a PDF")
            if image.width * image.height > MAX_PIXELS:
                raise ReceiptError("This image is too large")
            # A new name for the result: Image.open gives an "ImageFile", these give an "Image"
            photo = ImageOps.exif_transpose(image).convert("RGB")   # right way up; no alpha
            photo.thumbnail((MAX_SIDE, MAX_SIDE))         # keeps the shape; never enlarges
            out = io.BytesIO()
            photo.save(out, format="JPEG", quality=80, optimize=True)   # no EXIF is copied
            return out.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ReceiptError("This file is not a photo or PDF we can read") from None


def prepare(raw: bytes) -> tuple[bytes, str]:
    """Check and clean an upload. Returns (bytes to store, content type)."""
    if len(raw) > MAX_UPLOAD:
        raise ReceiptError("The file is too big (the limit is 5 MB)")
    if not raw:
        raise ReceiptError("The file is empty")
    if raw.startswith(b"%PDF-"):
        if len(raw) > MAX_PDF:
            raise ReceiptError("A PDF can be at most 2 MB")
        return raw, "application/pdf"
    return _shrink_photo(raw), "image/jpeg"


def used_bytes(db: Session, user_id: int, except_expense: int | None = None) -> int:
    query = select(func.coalesce(func.sum(Receipt.size), 0)).where(Receipt.user_id == user_id)
    if except_expense is not None:
        query = query.where(Receipt.expense_id != except_expense)
    return int(db.scalar(query) or 0)


def attach(db: Session, expense: Expense, raw: bytes, filename: str) -> Receipt:
    """Store (or replace) the receipt of this expense."""
    data, content_type = prepare(raw)
    if used_bytes(db, expense.user_id, except_expense=expense.id) + len(data) > MAX_PER_USER:
        raise QuotaExceeded
    if expense.receipt is not None:
        expense.receipt = None          # delete-orphan: the old one is removed
        db.flush()
    expense.receipt = Receipt(user_id=expense.user_id, content_type=content_type,
                              size=len(data), original_name=filename[:100], data=data)
    db.commit()
    db.refresh(expense)
    assert expense.receipt is not None
    return expense.receipt


def detach(db: Session, expense: Expense) -> None:
    expense.receipt = None
    db.commit()
