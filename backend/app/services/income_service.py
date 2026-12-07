"""Business logic for income. Every function works only on ONE user's income."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Income
from app.schemas import IncomeCreate, IncomeUpdate
from app.services.expense_service import month_range


def list_income(db: Session, user_id: int, month: str | None = None) -> list[Income]:
    query = select(Income).where(Income.user_id == user_id)
    if month is not None:
        start, end = month_range(month)
        query = query.where(Income.received_on >= start, Income.received_on < end)
    return list(db.scalars(query.order_by(Income.received_on.desc(), Income.id.desc())))


def total_income(db: Session, user_id: int, month: str) -> float:
    start, end = month_range(month)
    total = db.scalar(
        select(func.coalesce(func.sum(Income.amount), 0))
        .where(Income.user_id == user_id, Income.received_on >= start, Income.received_on < end)
    )
    return round(float(total or 0), 2)


def get_income(db: Session, user_id: int, income_id: int) -> Income | None:
    return db.scalar(select(Income).where(Income.id == income_id, Income.user_id == user_id))


def create_income(db: Session, user_id: int, data: IncomeCreate) -> Income:
    income = Income(user_id=user_id, **data.model_dump())
    db.add(income)
    db.commit()
    db.refresh(income)
    return income


def update_income(db: Session, income: Income, data: IncomeUpdate) -> Income:
    for field, value in data.model_dump().items():
        setattr(income, field, value)
    db.commit()
    db.refresh(income)
    return income


def delete_income(db: Session, income: Income) -> None:
    db.delete(income)
    db.commit()
