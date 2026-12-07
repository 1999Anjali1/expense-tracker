"""The monthly summary report for one user. The adding-up is done by the database."""
from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.models import Category, Expense
from app.schemas import CategoryTotal, ExpenseRead, MonthTotal, Summary
from app.services.budget_service import budget_status, get_budget
from app.services.expense_service import month_range


def totals_by_category(db: Session, user_id: int, month: str) -> list[CategoryTotal]:
    start, end = month_range(month)
    total = func.sum(Expense.amount)
    rows = db.execute(
        select(Expense.category, total)
        .where(Expense.user_id == user_id, Expense.spent_on >= start, Expense.spent_on < end)
        .group_by(Expense.category)
        .order_by(total.desc())
    ).all()
    grand_total = sum(row[1] for row in rows) or 1
    return [
        CategoryTotal(category=Category(category), total=round(amount, 2),
                      percent=round(amount / grand_total * 100, 1))
        for category, amount in rows
    ]


def monthly_totals(db: Session, user_id: int) -> list[MonthTotal]:
    year = extract("year", Expense.spent_on)
    month = extract("month", Expense.spent_on)
    rows = db.execute(
        select(year, month, func.sum(Expense.amount))
        .where(Expense.user_id == user_id)
        .group_by(year, month)
        .order_by(year, month)
    ).all()
    return [MonthTotal(month=f"{int(y):04d}-{int(m):02d}", total=round(t, 2)) for y, m, t in rows]


def last_months(end_month: str, count: int) -> list[str]:
    """'2026-03', 4 -> ['2025-12', '2026-01', '2026-02', '2026-03'] (oldest first)."""
    year, month = map(int, end_month.split("-"))
    months = []
    for _ in range(count):
        months.append(f"{year:04d}-{month:02d}")
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return list(reversed(months))


def monthly_trend(db: Session, user_id: int, end_month: str, count: int = 12) -> list[MonthTotal]:
    """Total per month for the last `count` months, including months with no spending (0)."""
    months = last_months(end_month, count)
    start, _ = month_range(months[0])
    _, end = month_range(months[-1])
    year = extract("year", Expense.spent_on)
    month = extract("month", Expense.spent_on)
    rows = db.execute(
        select(year, month, func.sum(Expense.amount))
        .where(Expense.user_id == user_id, Expense.spent_on >= start, Expense.spent_on < end)
        .group_by(year, month)
    ).all()
    totals = {f"{int(y):04d}-{int(m):02d}": round(t, 2) for y, m, t in rows}
    return [MonthTotal(month=m, total=totals.get(m, 0)) for m in months]


def top_expenses(db: Session, user_id: int, limit: int = 3) -> list[Expense]:
    query = (select(Expense).where(Expense.user_id == user_id)
             .order_by(Expense.amount.desc()).limit(limit))
    return list(db.scalars(query))


def build_summary(db: Session, user_id: int, month: str) -> Summary:
    by_category = totals_by_category(db, user_id, month)
    total = round(sum(item.total for item in by_category), 2)
    return Summary(
        month=month,
        total=total,
        by_category=by_category,
        monthly_totals=monthly_totals(db, user_id),
        top_expenses=[ExpenseRead.model_validate(e) for e in top_expenses(db, user_id)],
        budget=budget_status(total, get_budget(db, user_id)),
    )
