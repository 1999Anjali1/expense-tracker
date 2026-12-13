"""Recurring (monthly) expenses and the job that turns them into real expenses."""
import calendar
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Expense, RecurringExpense
from app.schemas import RecurringCreate, RecurringUpdate

MAX_CATCH_UP = 24   # never create more than 2 years of expenses for one item in one run


def due_date(year: int, month: int, day_of_month: int) -> date:
    """The expense date in a given month. Day 31 in February becomes Feb 28 (or 29)."""
    last_day = calendar.monthrange(year, month)[1]
    return date(year, month, min(day_of_month, last_day))


def next_month(current: date, day_of_month: int) -> date:
    """The due date one month after `current`, keeping the original day when possible."""
    if current.month == 12:
        year, month = current.year + 1, 1
    else:
        year, month = current.year, current.month + 1
    return due_date(year, month, day_of_month)


def first_due_on_or_after(start: date, day_of_month: int, today: date) -> date:
    """Used when resuming: skip the months that passed while it was paused."""
    due = start
    while due < today:
        due = next_month(due, day_of_month)
    return due


def list_recurring(db: Session, user_id: int) -> list[RecurringExpense]:
    query = (select(RecurringExpense).where(RecurringExpense.user_id == user_id)
             .order_by(RecurringExpense.active.desc(), RecurringExpense.next_due,
                       RecurringExpense.id))
    return list(db.scalars(query))


def get_recurring(db: Session, user_id: int, recurring_id: int) -> RecurringExpense | None:
    return db.scalar(select(RecurringExpense).where(RecurringExpense.id == recurring_id,
                                                    RecurringExpense.user_id == user_id))


def create_recurring(db: Session, user_id: int, data: RecurringCreate) -> RecurringExpense:
    item = RecurringExpense(
        user_id=user_id, amount=data.amount, category=data.category,
        description=data.description, day_of_month=data.spent_on.day,
        next_due=data.spent_on, active=True, account_id=data.account_id,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item


def update_recurring(db: Session, item: RecurringExpense, data: RecurringUpdate,
                     today: date) -> RecurringExpense:
    item.amount = data.amount
    item.category = data.category
    item.description = data.description
    item.account_id = data.account_id
    if data.spent_on != item.next_due:          # a new date was chosen
        item.day_of_month = data.spent_on.day
        item.next_due = data.spent_on
    if data.active and not item.active:          # resuming: no expenses for the paused months
        item.next_due = first_due_on_or_after(item.next_due, item.day_of_month, today)
    item.active = data.active
    db.commit()
    db.refresh(item)
    return item


def delete_recurring(db: Session, item: RecurringExpense) -> None:
    """Stops future expenses. Expenses that were already created are kept."""
    db.delete(item)
    db.commit()


def create_due_expenses(db: Session, today: date, user_id: int | None = None) -> int:
    """Create every expense that is due up to `today`. Safe to run any number of times.

    user_id=None means every user (the background job); a number means one user.
    """
    query = select(RecurringExpense).where(RecurringExpense.active.is_(True),
                                           RecurringExpense.next_due <= today)
    if user_id is not None:
        query = query.where(RecurringExpense.user_id == user_id)
    created = 0
    for item in db.scalars(query).all():
        for _ in range(MAX_CATCH_UP):
            if item.next_due > today:
                break
            db.add(Expense(user_id=item.user_id, amount=item.amount, category=item.category,
                           description=item.description, spent_on=item.next_due,
                           account_id=item.account_id))
            item.next_due = next_month(item.next_due, item.day_of_month)
            created += 1
        db.commit()   # the new expenses and the moved date are saved together
    return created
