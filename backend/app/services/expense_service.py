"""Business logic for expenses. Every function works only on ONE user's expenses."""
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Expense
from app.schemas import ExpenseCreate, ExpenseUpdate
from app.services import tag_service


def month_range(month: str) -> tuple[date, date]:
    """'2026-12' -> (2026-12-01, 2027-01-01): first day of the month and first day of the next."""
    year, mon = map(int, month.split("-"))
    start = date(year, mon, 1)
    end = date(year + 1, 1, 1) if mon == 12 else date(year, mon + 1, 1)
    return start, end


def list_expenses(db: Session, user_id: int, category: str | None = None,
                  month: str | None = None) -> list[Expense]:
    query = select(Expense).where(Expense.user_id == user_id)
    if category is not None:
        query = query.where(Expense.category == category)
    if month is not None:
        start, end = month_range(month)
        query = query.where(Expense.spent_on >= start, Expense.spent_on < end)
    return list(db.scalars(query.order_by(Expense.spent_on, Expense.id)))


# The columns the user may sort by ("-" in front means largest/newest first)
SORT_COLUMNS = {
    "date": Expense.spent_on,
    "amount": Expense.amount,
    "category": Expense.category,
    "description": Expense.description,
}


def search_expenses(
    db: Session,
    user_id: int,
    *,
    q: str | None = None,
    category: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    account_id: int | None = None,
    tag: str | None = None,
    sort: str = "-date",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Expense], int]:
    """Search one user's expenses. Returns (the expenses on this page, total number of matches)."""
    query = select(Expense).where(Expense.user_id == user_id)
    if q and q.strip():
        # case-insensitive "contains"; autoescape makes % and _ normal characters
        query = query.where(func.lower(Expense.description).contains(q.strip().lower(),
                                                                     autoescape=True))
    if category is not None:
        query = query.where(Expense.category == category)
    if date_from is not None:
        query = query.where(Expense.spent_on >= date_from)
    if date_to is not None:
        query = query.where(Expense.spent_on <= date_to)
    if account_id is not None:
        query = query.where(Expense.account_id == account_id)
    if tag:
        query = query.where(Expense.id.in_(tag_service.expense_ids_with_tag(user_id, tag)))

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0

    descending = sort.startswith("-")
    column = SORT_COLUMNS[sort.lstrip("-")]
    order = column.desc() if descending else column.asc()
    tie_breaker = Expense.id.desc() if descending else Expense.id.asc()   # stable page order
    query = query.order_by(order, tie_breaker).offset((page - 1) * page_size).limit(page_size)
    return list(db.scalars(query)), total


def get_expense(db: Session, user_id: int, expense_id: int) -> Expense | None:
    """Returns None if the expense does not exist OR belongs to someone else."""
    return db.scalar(select(Expense).where(Expense.id == expense_id, Expense.user_id == user_id))


def create_expense(db: Session, user_id: int, data: ExpenseCreate) -> Expense:
    expense = Expense(user_id=user_id, **data.model_dump(exclude={"tags"}))
    expense.tag_list = tag_service.get_or_create(db, user_id, data.tags)
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


def update_expense(db: Session, expense: Expense, data: ExpenseUpdate) -> Expense:
    for field, value in data.model_dump(exclude={"tags"}).items():
        setattr(expense, field, value)
    expense.tag_list = tag_service.get_or_create(db, expense.user_id, data.tags)
    db.flush()
    tag_service.remove_unused(db, expense.user_id)    # a tag nobody uses any more goes away
    db.commit()
    db.refresh(expense)
    return expense


def delete_expense(db: Session, expense: Expense) -> None:
    db.delete(expense)               # its tag links go with it
    db.flush()
    tag_service.remove_unused(db, expense.user_id)
    db.commit()
