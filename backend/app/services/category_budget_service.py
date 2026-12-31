"""Business logic for budgets per category. Every function works only on ONE user's data."""
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import CategoryBudget, Expense
from app.schemas import BudgetIn, CategoryBudgetStatus
from app.services.budget_service import apply, status_of
from app.services.category_service import names_to_show
from app.services.expense_service import month_range


def list_category_budgets(db: Session, user_id: int, month: str) -> list[CategoryBudgetStatus]:
    """One row per category (even ones with no limit), with what was spent this month."""
    start, end = month_range(month)
    rows = db.execute(
        select(Expense.category, func.sum(Expense.amount))
        .where(Expense.user_id == user_id, Expense.spent_on >= start, Expense.spent_on < end)
        .group_by(Expense.category)
    ).all()
    spent = {category: round(amount, 2) for category, amount in rows}
    limits = {
        limit.category: limit
        for limit in db.scalars(select(CategoryBudget).where(CategoryBudget.user_id == user_id))
    }
    return [
        CategoryBudgetStatus(
            category=category,
            **status_of(db, limits.get(category), spent.get(category, 0), month).model_dump(),
        )
        for category in names_to_show(db, user_id, spent, limits)
    ]


def get_category_budget(db: Session, user_id: int, category: str) -> CategoryBudget | None:
    return db.scalar(
        select(CategoryBudget).where(CategoryBudget.user_id == user_id,
                                     CategoryBudget.category == category)
    )


def set_category_budget(db: Session, user_id: int, category: str,
                        data: BudgetIn) -> CategoryBudget:
    """Create the limit for this category, or change it if it already exists."""
    limit = get_category_budget(db, user_id, category)
    if limit is None:
        limit = CategoryBudget(user_id=user_id, category=category,
                               monthly_amount=data.monthly_amount, carry_base=0)
        db.add(limit)
    apply(db, limit, data)
    db.commit()
    db.refresh(limit)
    return limit


def delete_category_budget(db: Session, user_id: int, category: str) -> bool:
    limit = get_category_budget(db, user_id, category)
    if limit is None:
        return False
    db.delete(limit)
    db.commit()
    return True
