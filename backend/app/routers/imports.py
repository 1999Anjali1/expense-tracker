"""Import a bank statement: preview (nothing saved), then import the chosen rows."""
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from pydantic import ValidationError

from app.dependencies import CurrentUser, DbSession
from app.routers.accounts import check_accounts
from app.routers.categories import check_categories
from app.schemas import ColumnMapping, ImportCommit, ImportPreview, ImportResult
from app.services import import_service

router = APIRouter(prefix="/api/import", tags=["import"])


@router.post("/preview", response_model=ImportPreview)
async def preview(
    user: CurrentUser,
    db: DbSession,
    file: Annotated[UploadFile, File(description="The bank statement as a .csv file")],
    mapping: Annotated[str | None, Form(description="ColumnMapping as JSON, to override "
                                                    "the guessed columns")] = None,
):
    """Read the file and return the rows with suggested categories. Nothing is saved."""
    if not (file.filename or "").lower().endswith((".csv", ".txt")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Please choose a .csv file (export it from your bank)")
    raw = await file.read(import_service.MAX_BYTES + 1)   # never read more than we allow
    try:
        chosen = ColumnMapping.model_validate_json(mapping) if mapping else None
        return import_service.preview(db, user.id, raw, chosen)
    except ValidationError:
        raise HTTPException(status_code=422, detail="The column choice is not valid") from None
    except import_service.StatementError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from None


@router.post("/commit", response_model=ImportResult, status_code=status.HTTP_201_CREATED)
def commit(data: ImportCommit, user: CurrentUser, db: DbSession):
    """Save the rows the user checked. Each one is validated like a normal expense."""
    check_accounts(db, user.id, *(item.account_id for item in data.items))
    check_categories(db, user.id, *(item.category for item in data.items))
    return ImportResult(created=import_service.commit(db, user.id, data.items))
