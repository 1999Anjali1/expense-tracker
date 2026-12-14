"""HTTP endpoints for receipts split across categories."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, status

from app.dependencies import CurrentUser, DbSession
from app.models import Expense
from app.routers.accounts import check_accounts
from app.routers.categories import check_categories
from app.schemas import SplitIn, SplitRead
from app.services import split_service

router = APIRouter(prefix="/api/expenses/splits", tags=["expenses"])


def get_parts_or_404(user: CurrentUser, db: DbSession,
                     split_id: Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")]) -> list[Expense]:
    parts = split_service.get_parts(db, user.id, split_id)
    if not parts:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Split not found")
    return parts


FoundParts = Annotated[list[Expense], Depends(get_parts_or_404)]


def check(db: DbSession, user_id: int, data: SplitIn) -> None:
    check_accounts(db, user_id, data.account_id)
    check_categories(db, user_id, *(part.category for part in data.parts))


@router.post("", response_model=SplitRead, status_code=status.HTTP_201_CREATED)
def create_split(data: SplitIn, user: CurrentUser, db: DbSession):
    """Save one receipt as several expenses, one per category."""
    check(db, user.id, data)
    return split_service.create(db, user.id, data)


@router.get("/{split_id}", response_model=SplitRead)
def read_split(parts: FoundParts):
    return split_service.to_read(parts)


@router.put("/{split_id}", response_model=SplitRead)
def update_split(data: SplitIn, parts: FoundParts, user: CurrentUser, db: DbSession):
    """Replace all the parts (PUT sends the whole receipt)."""
    check(db, user.id, data)
    return split_service.replace(db, parts, data)


@router.delete("/{split_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_split(parts: FoundParts, db: DbSession) -> None:
    """Delete every part of the receipt."""
    split_service.delete(db, parts)
