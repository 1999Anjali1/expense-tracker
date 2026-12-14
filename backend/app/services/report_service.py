"""The Reports page: a whole year, this month vs last month, and CSV export."""
import csv
import io
from collections.abc import Iterator
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Expense, Income
from app.schemas import CategoryChange, CategoryTotal, MonthComparison, YearMonth, YearReport
from app.services.category_service import names_to_show
from app.services.expense_service import month_range
from app.services.summary_service import _totals_per_month, last_months


def percent_change(new: float, old: float) -> float | None:
    """+25.0 means 25% more than before. None when there is nothing to compare with."""
    if old == 0:
        return None
    return round((new - old) / old * 100, 1)


def _spent_by_category(db: Session, user_id: int, start: date, end: date) -> dict[str, float]:
    rows = db.execute(
        select(Expense.category, func.sum(Expense.amount))
        .where(Expense.user_id == user_id, Expense.spent_on >= start, Expense.spent_on < end)
        .group_by(Expense.category)
    ).all()
    return {category: round(total, 2) for category, total in rows}


def year_report(db: Session, user_id: int, year: int) -> YearReport:
    start, end = date(year, 1, 1), date(year + 1, 1, 1)
    spent = _totals_per_month(db, Expense, Expense.spent_on, Expense.amount, user_id, start, end)
    received = _totals_per_month(db, Income, Income.received_on, Income.amount, user_id, start,
                                 end)
    months = [
        YearMonth(month=m, spent=spent.get(m, 0), income=received.get(m, 0),
                  savings=round(received.get(m, 0) - spent.get(m, 0), 2))
        for m in last_months(f"{year:04d}-12", 12)
    ]
    total_spent = round(sum(m.spent for m in months), 2)
    total_income = round(sum(m.income for m in months), 2)
    total_savings = round(total_income - total_spent, 2)

    by_category = sorted(_spent_by_category(db, user_id, start, end).items(),
                         key=lambda item: item[1], reverse=True)
    return YearReport(
        year=year, months=months, total_spent=total_spent, total_income=total_income,
        total_savings=total_savings,
        savings_rate=round(total_savings / total_income * 100, 1) if total_income else None,
        by_category=[
            CategoryTotal(category=category, total=total,
                          percent=round(total / (total_spent or 1) * 100, 1))
            for category, total in by_category
        ],
    )


def compare_months(db: Session, user_id: int, month: str) -> MonthComparison:
    previous = last_months(month, 2)[0]
    this_totals = _spent_by_category(db, user_id, *month_range(month))
    last_totals = _spent_by_category(db, user_id, *month_range(previous))

    rows = []
    for category in names_to_show(db, user_id, this_totals, last_totals):
        now, before = this_totals.get(category, 0), last_totals.get(category, 0)
        rows.append(CategoryChange(category=category, this_month=now, last_month=before,
                                   change=round(now - before, 2),
                                   change_percent=percent_change(now, before)))
    rows.sort(key=lambda row: abs(row.change), reverse=True)

    total_now = round(sum(this_totals.values()), 2)
    total_before = round(sum(last_totals.values()), 2)
    return MonthComparison(
        month=month, previous_month=previous, total_this_month=total_now,
        total_last_month=total_before, change=round(total_now - total_before, 2),
        change_percent=percent_change(total_now, total_before), categories=rows,
    )


def safe_cell(value: str) -> str:
    """Stop 'CSV injection': Excel runs text that starts with = + - @ as a formula."""
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") else value


def expenses_between(db: Session, user_id: int, date_from: date, date_to: date) -> list[Expense]:
    """Read the rows BEFORE streaming starts, while the request's database session is open."""
    query = (select(Expense)
             .where(Expense.user_id == user_id, Expense.spent_on >= date_from,
                    Expense.spent_on <= date_to)
             .order_by(Expense.spent_on, Expense.id))
    return list(db.scalars(query))


def csv_lines(expenses: list[Expense]) -> Iterator[str]:
    """The CSV file, one line at a time, so the response starts straight away."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)

    def take() -> str:
        text = buffer.getvalue()
        buffer.seek(0)
        buffer.truncate(0)
        return text

    yield "\ufeff"                                   # tells Excel the file is UTF-8
    writer.writerow(["Date", "Category", "Description", "Amount (QAR)"])
    yield take()
    for expense in expenses:
        writer.writerow([expense.spent_on.isoformat(), expense.category,
                         safe_cell(expense.description), f"{expense.amount:.2f}"])
        yield take()
