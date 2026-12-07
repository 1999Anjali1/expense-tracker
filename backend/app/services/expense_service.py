"""Business logic for expenses. Routers call these functions; they never touch HTTP."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Category, Expense
from app.schemas import ExpenseCreate, ExpenseUpdate


def month_range(month: str) -> tuple[date, date]:
    """'2026-12' -> (2026-12-01, 2027-01-01): first day of the month and first day of the next."""
    year, mon = map(int, month.split("-"))
    start = date(year, mon, 1)
    end = date(year + 1, 1, 1) if mon == 12 else date(year, mon + 1, 1)
    return start, end


def list_expenses(db: Session, category: Category | None = None,
                  month: str | None = None) -> list[Expense]:
    query = select(Expense).order_by(Expense.spent_on, Expense.id)
    if category is not None:
        query = query.where(Expense.category == category)
    if month is not None:
        start, end = month_range(month)
        query = query.where(Expense.spent_on >= start, Expense.spent_on < end)
    return list(db.scalars(query))


def get_expense(db: Session, expense_id: int) -> Expense | None:
    return db.get(Expense, expense_id)


def create_expense(db: Session, data: ExpenseCreate) -> Expense:
    expense = Expense(**data.model_dump())
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def update_expense(db: Session, expense: Expense, data: ExpenseUpdate) -> Expense:
    for field, value in data.model_dump().items():
        setattr(expense, field, value)
    db.commit()
    db.refresh(expense)
    return expense


def delete_expense(db: Session, expense: Expense) -> None:
    db.delete(expense)
    db.commit()
