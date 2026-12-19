"""The month calendar: what was spent and received on each day, and the bills still to come.

Two GROUP BY queries (expenses per day, income per day) fill the whole month, so the page
needs one request, however many expenses there are. A recurring expense shows as a bill on
the day it will be added, only if that day is not processed yet (once it is added, it is a
normal expense and is counted in "spent").
"""
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Expense, Income, RecurringExpense
from app.schemas import CalendarBill, CalendarDay, CalendarMonth
from app.services.expense_service import month_range
from app.services.recurring_service import due_date


def month_calendar(db: Session, user_id: int, month: str) -> CalendarMonth:
    first, next_first = month_range(month)       # the end is the 1st of the NEXT month
    last = next_first - timedelta(days=1)
    spent = {day: (total, count) for day, total, count in db.execute(
        select(Expense.spent_on, func.sum(Expense.amount), func.count())
        .where(Expense.user_id == user_id, Expense.spent_on.between(first, last))
        .group_by(Expense.spent_on))}
    income: dict[date, float] = {day: total for day, total in db.execute(
        select(Income.received_on, func.sum(Income.amount))
        .where(Income.user_id == user_id, Income.received_on.between(first, last))
        .group_by(Income.received_on))}

    days = []
    day = first
    while day <= last:
        total, count = spent.get(day, (0.0, 0))
        days.append(CalendarDay(date=day, spent=round(total or 0, 2), expenses=count,
                                income=round(income.get(day, 0) or 0, 2)))
        day += timedelta(days=1)

    bills = []
    for item in db.scalars(select(RecurringExpense).where(
            RecurringExpense.user_id == user_id, RecurringExpense.active.is_(True))):
        when = due_date(first.year, first.month, item.day_of_month)
        if when >= item.next_due:                  # not added yet (else it is an expense)
            bills.append(CalendarBill(date=when, recurring_id=item.id,
                                      description=item.description, category=item.category,
                                      amount=item.amount))
    bills.sort(key=lambda bill: (bill.date, bill.description))

    return CalendarMonth(
        month=month,
        days=days,
        bills=bills,
        total_spent=round(sum(d.spent for d in days), 2),
        total_income=round(sum(d.income for d in days), 2),
        bills_total=round(sum(b.amount for b in bills), 2),
        busiest_day=max((d.spent for d in days), default=0),
    )
