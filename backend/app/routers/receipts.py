"""HTTP endpoints for the receipt photo (or PDF) of an expense."""
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Response, UploadFile, status
from fastapi.concurrency import run_in_threadpool

from app.dependencies import CurrentUser, DbSession
from app.routers.expenses import FoundExpense
from app.schemas import ReceiptInfo, ReceiptScan, StorageUse
from app.services import import_service, ocr_service, receipt_service

router = APIRouter(tags=["receipts"])


@router.put("/api/expenses/{expense_id}/receipt", response_model=ReceiptInfo)
async def upload_receipt(
    expense: FoundExpense,
    db: DbSession,
    file: Annotated[UploadFile, File(description="A photo (JPEG, PNG, WebP) or a PDF, max 5 MB")],
):
    """Attach a receipt to the expense (replaces the one it had)."""
    raw = await file.read(receipt_service.MAX_UPLOAD + 1)   # never read more than we allow
    try:
        return receipt_service.attach(db, expense, raw, file.filename or "")
    except receipt_service.ReceiptError as error:
        status_code = 413 if len(raw) > receipt_service.MAX_UPLOAD else 400
        raise HTTPException(status_code=status_code, detail=str(error)) from None
    except receipt_service.QuotaExceeded:
        raise HTTPException(status_code=413, detail="Your receipts use all of your 25 MB. "
                                                    "Remove some old ones first.") from None


@router.get("/api/expenses/{expense_id}/receipt", response_class=Response,
            responses={200: {"content": {"image/jpeg": {}, "application/pdf": {}}}})
def download_receipt(expense: FoundExpense):
    """The receipt file itself. Needs the login token, like every other endpoint."""
    receipt = expense.receipt
    if receipt is None:
        raise HTTPException(status_code=404, detail="This expense has no receipt")
    extension = "pdf" if receipt.content_type == "application/pdf" else "jpg"
    return Response(
        content=receipt.data,
        media_type=receipt.content_type,
        headers={
            "Content-Disposition": f'inline; filename="receipt-{expense.id}.{extension}"',
            "Cache-Control": "private, no-store",       # personal data: no shared caches
            "X-Content-Type-Options": "nosniff",         # never guess another file type
            "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'",
        },
    )


@router.delete("/api/expenses/{expense_id}/receipt", status_code=status.HTTP_204_NO_CONTENT)
def delete_receipt(expense: FoundExpense, db: DbSession) -> None:
    if expense.receipt is None:
        raise HTTPException(status_code=404, detail="This expense has no receipt")
    receipt_service.detach(db, expense)


@router.post("/api/receipts/read", response_model=ReceiptScan)
async def read_receipt(
    user: CurrentUser,
    db: DbSession,
    file: Annotated[UploadFile, File(description="A receipt photo or e-receipt PDF, max 5 MB")],
):
    """Read the shop, total and date from a receipt. Nothing is saved."""
    raw = await file.read(receipt_service.MAX_UPLOAD + 1)
    try:
        # OCR takes a few seconds of CPU: run it in a worker thread, not in the event loop
        text = await run_in_threadpool(ocr_service.extract_text, raw)
    except ocr_service.OcrUnavailable:
        raise HTTPException(status_code=503, detail="Reading receipts is not set up on this "
                                                    "server (Tesseract is missing)") from None
    except ocr_service.OcrBusy:
        raise HTTPException(status_code=503, detail="Busy reading other receipts. "
                                                    "Try again in a moment.") from None
    except receipt_service.ReceiptError as error:
        status_code = 413 if len(raw) > receipt_service.MAX_UPLOAD else 400
        raise HTTPException(status_code=status_code, detail=str(error)) from None
    found = ocr_service.parse(text)
    category, _ = import_service.suggest_category(
        found["merchant"] or "", import_service.learned_categories(db, user.id))
    return ReceiptScan(category=category, **found)


@router.get("/api/receipts/usage", response_model=StorageUse)
def storage_use(user: CurrentUser, db: DbSession):
    """How much of the receipt storage is used."""
    return StorageUse(used=receipt_service.used_bytes(db, user.id),
                      limit=receipt_service.MAX_PER_USER)
