"""The monthly summary report. The adding-up (SUM, GROUP BY) is done by the database."""
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.models import Category, Expense
from app.schemas import CategoryTotal, ExpenseRead, MonthTotal, Summary
from app.services.budget_service import budget_status, get_budget
from app.services.expense_service import month_range


def totals_by_category(db: Session, month: str) -> list[CategoryTotal]:
    start, end = month_range(month)
    total = func.sum(Expense.amount)
    rows = db.execute(
        select(Expense.category, total)
        .where(Expense.spent_on >= start, Expense.spent_on < end)
        .group_by(Expense.category)
        .order_by(total.desc())
    ).all()
    grand_total = sum(row[1] for row in rows) or 1
    return [
        CategoryTotal(category=Category(category), total=round(amount, 2),
                      percent=round(amount / grand_total * 100, 1))
        for category, amount in rows
    ]


def monthly_totals(db: Session) -> list[MonthTotal]:
    year = extract("year", Expense.spent_on)
    month = extract("month", Expense.spent_on)
    rows = db.execute(
        select(year, month, func.sum(Expense.amount)).group_by(year, month).order_by(year, month)
    ).all()
    return [MonthTotal(month=f"{int(y):04d}-{int(m):02d}", total=round(t, 2)) for y, m, t in rows]


def top_expenses(db: Session, limit: int = 3) -> list[Expense]:
    return list(db.scalars(select(Expense).order_by(Expense.amount.desc()).limit(limit)))


def build_summary(db: Session, month: str) -> Summary:
    by_category = totals_by_category(db, month)
    total = round(sum(item.total for item in by_category), 2)
    return Summary(
        month=month,
        total=total,
        by_category=by_category,
        monthly_totals=monthly_totals(db),
        top_expenses=[ExpenseRead.model_validate(e) for e in top_expenses(db)],
        budget=budget_status(total, get_budget(db)),
    )
