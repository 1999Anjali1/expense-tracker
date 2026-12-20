"""HTTP endpoints for expenses. Every endpoint needs a logged-in user."""
import math
from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import CurrentUser, DbSession
from app.models import Expense
from app.routers.accounts import check_accounts
from app.routers.categories import check_categories
from app.schemas import ExpenseCreate, ExpensePage, ExpenseRead, ExpenseUpdate
from app.services import expense_service, rate_service, sms_service

router = APIRouter(prefix="/api/expenses", tags=["expenses"])

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"   # YYYY-MM with a real month 01-12

SortOption = Literal[
    "date", "-date", "amount", "-amount", "category", "-category", "description", "-description"
]


def get_expense_or_404(expense_id: int, user: CurrentUser, db: DbSession) -> Expense:
    """Find the user's expense from the URL, or stop with 404 (also for other users' expenses)."""
    expense = expense_service.get_expense(db, user.id, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense


FoundExpense = Annotated[Expense, Depends(get_expense_or_404)]


@router.get("", response_model=list[ExpenseRead])
def list_expenses(
    user: CurrentUser,
    db: DbSession,
    category: Annotated[str | None, Query(max_length=20)] = None,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
):
    return expense_service.list_expenses(db, user.id, category, month)


# Must come BEFORE "/{expense_id}", otherwise "search" would be read as an expense id
@router.get("/search", response_model=ExpensePage)
def search_expenses(
    user: CurrentUser,
    db: DbSession,
    q: Annotated[str | None, Query(max_length=100, description="Text in the description")] = None,
    category: Annotated[str | None, Query(max_length=20)] = None,
    date_from: date | None = None,
    date_to: date | None = None,
    account_id: int | None = None,
    tag: Annotated[str | None, Query(max_length=30, description="Only with this tag")] = None,
    sort: SortOption = "-date",
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    """Search, filter, sort and page through the user's expenses."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be before date_to")
    items, total = expense_service.search_expenses(
        db, user.id, q=q, category=category, date_from=date_from, date_to=date_to,
        account_id=account_id, tag=tag.strip().lstrip("#").lower() if tag else None,
        sort=sort, page=page, page_size=page_size,
    )
    return ExpensePage(
        items=[ExpenseRead.model_validate(e) for e in items],
        total=total,
        page=page,
        page_size=page_size,
        pages=max(1, math.ceil(total / page_size)),
    )


@router.get("/{expense_id}", response_model=ExpenseRead)
def read_expense(expense: FoundExpense):
    return expense


@router.post("", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED)
def create_expense(data: ExpenseCreate, user: CurrentUser, db: DbSession):
    check_accounts(db, user.id, data.account_id)
    check_categories(db, user.id, data.category)
    convert_currency(db, data, user.currency)
    return expense_service.create_expense(db, user.id, data)


def convert_currency(db: DbSession, data: ExpenseCreate | ExpenseUpdate, home: str) -> None:
    """Paid in another currency: work out the amount in the user's own currency."""
    try:
        rate_service.convert(db, data, home)
    except rate_service.RateUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from None


@router.put("/{expense_id}", response_model=ExpenseRead)
def update_expense(data: ExpenseUpdate, expense: FoundExpense, user: CurrentUser,
                   db: DbSession):
    check_accounts(db, user.id, data.account_id)
    check_categories(db, user.id, data.category)
    convert_currency(db, data, user.currency)
    old_category = expense.category
    updated = expense_service.update_expense(db, expense, data)
    sms_service.learn(db, updated, old_category)   # from a bank SMS: remember the shop's category
    return updated


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(expense: FoundExpense, db: DbSession) -> None:
    expense_service.delete_expense(db, expense)
