"""HTTP endpoints for recurring (monthly) expenses. Every endpoint needs a logged-in user."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.dependencies import CurrentUser, DbSession
from app.models import RecurringExpense
from app.routers.accounts import check_accounts
from app.routers.categories import check_categories
from app.schemas import RecurringCreate, RecurringRead, RecurringRun, RecurringUpdate
from app.services import recurring_service

router = APIRouter(prefix="/api/recurring", tags=["recurring"])


def get_recurring_or_404(recurring_id: int, user: CurrentUser, db: DbSession) -> RecurringExpense:
    item = recurring_service.get_recurring(db, user.id, recurring_id)
    if item is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="Recurring expense not found")
    return item


FoundRecurring = Annotated[RecurringExpense, Depends(get_recurring_or_404)]


@router.get("", response_model=list[RecurringRead])
def list_recurring(user: CurrentUser, db: DbSession):
    return recurring_service.list_recurring(db, user.id)


@router.post("", response_model=RecurringRead, status_code=status.HTTP_201_CREATED)
def create_recurring(data: RecurringCreate, user: CurrentUser, db: DbSession):
    """If the first date is today or earlier, that expense is created straight away."""
    check_accounts(db, user.id, data.account_id)
    check_categories(db, user.id, data.category)
    item = recurring_service.create_recurring(db, user.id, data)
    recurring_service.create_due_expenses(db, date.today(), user.id)
    db.refresh(item)
    return item


@router.put("/{recurring_id}", response_model=RecurringRead)
def update_recurring(data: RecurringUpdate, item: FoundRecurring, user: CurrentUser,
                     db: DbSession):
    check_accounts(db, user.id, data.account_id)
    check_categories(db, user.id, data.category)
    item = recurring_service.update_recurring(db, item, data, date.today())
    recurring_service.create_due_expenses(db, date.today(), user.id)
    db.refresh(item)
    return item


@router.delete("/{recurring_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_recurring(item: FoundRecurring, db: DbSession) -> None:
    recurring_service.delete_recurring(db, item)


@router.post("/run", response_model=RecurringRun)
def run_now(user: CurrentUser, db: DbSession):
    """Create this user's due expenses now (the background job also does this)."""
    return RecurringRun(created=recurring_service.create_due_expenses(db, date.today(), user.id))
