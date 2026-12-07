"""HTTP endpoints for expenses. Every endpoint needs a logged-in user."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import CurrentUser, DbSession
from app.models import Category, Expense
from app.schemas import ExpenseCreate, ExpenseRead, ExpenseUpdate
from app.services import expense_service

router = APIRouter(prefix="/api/expenses", tags=["expenses"])

MONTH_PATTERN = r"^\d{4}-(0[1-9]|1[0-2])$"   # YYYY-MM with a real month 01-12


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
    category: Category | None = None,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
):
    return expense_service.list_expenses(db, user.id, category, month)


@router.get("/{expense_id}", response_model=ExpenseRead)
def read_expense(expense: FoundExpense):
    return expense


@router.post("", response_model=ExpenseRead, status_code=status.HTTP_201_CREATED)
def create_expense(data: ExpenseCreate, user: CurrentUser, db: DbSession):
    return expense_service.create_expense(db, user.id, data)


@router.put("/{expense_id}", response_model=ExpenseRead)
def update_expense(data: ExpenseUpdate, expense: FoundExpense, db: DbSession):
    return expense_service.update_expense(db, expense, data)


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_expense(expense: FoundExpense, db: DbSession) -> None:
    expense_service.delete_expense(db, expense)
