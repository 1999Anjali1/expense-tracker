"""Business logic for expenses. Every function works only on ONE user's expenses."""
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


def list_expenses(db: Session, user_id: int, category: Category | None = None,
                  month: str | None = None) -> list[Expense]:
    query = select(Expense).where(Expense.user_id == user_id)
    if category is not None:
        query = query.where(Expense.category == category)
    if month is not None:
        start, end = month_range(month)
        query = query.where(Expense.spent_on >= start, Expense.spent_on < end)
    return list(db.scalars(query.order_by(Expense.spent_on, Expense.id)))


def get_expense(db: Session, user_id: int, expense_id: int) -> Expense | None:
    """Returns None if the expense does not exist OR belongs to someone else."""
    return db.scalar(select(Expense).where(Expense.id == expense_id, Expense.user_id == user_id))


def create_expense(db: Session, user_id: int, data: ExpenseCreate) -> Expense:
    expense = Expense(user_id=user_id, **data.model_dump())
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
