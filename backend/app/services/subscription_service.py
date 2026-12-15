"""Subscription finder: spot payments that come back every month (Netflix, the gym, Ooredoo)
in the user's expenses, and offer to turn them into recurring expenses.

Rules (each is tested):
- same description, once the parts that change are removed ("Ooredoo bill Nov 2026" and
  "Ooredoo bill - Dec" are the same payment)
- at least 3 times, at most once per month, about a month apart (24-38 days; one missed month
  is fine), and the last one less than 45 days ago (still being paid)
- amounts close to each other (within 30% of the usual amount; bills like electricity vary)
- not already a recurring expense, and not dismissed by the user ("not a subscription")
"""
import hashlib
import re
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import median

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import DismissedSuggestion, Expense, RecurringExpense
from app.schemas import SubscriptionSuggestion
from app.services.recurring_service import next_month

LOOK_BACK_DAYS = 400
MONTHS = ("january february march april may june july august september october november "
          "december jan feb mar apr jun jul aug sep sept oct nov dec").split()
NOISE = re.compile(r"\b(?:" + "|".join(MONTHS) + r")\b|[#№]?\d+|[^\w\s]", re.UNICODE)


def normalise(description: str) -> str:
    """'Netflix - Dec 2026 #4471' -> 'netflix' (months, numbers and symbols removed)."""
    return " ".join(NOISE.sub(" ", description.lower()).split())


DISPLAY_NOISE = re.compile(r"\b(?:" + "|".join(MONTHS) + r")\b|[#№]?\d+", re.IGNORECASE)


def clean_name(description: str) -> str:
    """A name for the recurring expense, without the month or numbers:
    'Ooredoo Fiber Dec' -> 'Ooredoo Fiber', 'Netflix - Dec 2026 #4471' -> 'Netflix'."""
    words = DISPLAY_NOISE.sub(" ", description).split()
    name = " ".join(word for word in words if any(char.isalnum() for char in word))
    return name or description


def key_of(description: str) -> str:
    """A short, URL-safe id for a payment (used to dismiss or accept a suggestion)."""
    return hashlib.sha256(normalise(description).encode()).hexdigest()[:16]


def _is_monthly(dates: list[date]) -> bool:
    if len(dates) < 3 or len({(d.year, d.month) for d in dates}) != len(dates):
        return False                                    # too few, or twice in one month
    gaps = [(b - a).days for a, b in zip(dates, dates[1:], strict=False)]
    normal = sum(24 <= gap <= 38 for gap in gaps)
    missed = sum(50 <= gap <= 70 for gap in gaps)       # one month without the payment
    return normal + missed == len(gaps) and missed <= 1 and normal >= 2


def _amount_steady(amounts: list[float]) -> bool:
    usual = median(amounts)
    return all(abs(amount - usual) <= 0.3 * usual for amount in amounts)


def next_due_after(last: date, day: int, today: date) -> date:
    """The first payment date after both the last payment and today."""
    due = next_month(last, day)
    while due <= today:
        due = next_month(due, day)
    return due


def find(db: Session, user_id: int, today: date) -> list[SubscriptionSuggestion]:
    expenses = db.scalars(select(Expense).where(
        Expense.user_id == user_id, Expense.split_id.is_(None),
        Expense.spent_on >= today - timedelta(days=LOOK_BACK_DAYS), Expense.spent_on <= today,
    ).order_by(Expense.spent_on))
    groups: dict[str, list[Expense]] = defaultdict(list)
    for expense in expenses:
        if normalise(expense.description):
            groups[key_of(expense.description)].append(expense)

    already = {key_of(item.description) for item in db.scalars(
        select(RecurringExpense).where(RecurringExpense.user_id == user_id))}
    dismissed = set(db.scalars(select(DismissedSuggestion.key)
                               .where(DismissedSuggestion.user_id == user_id)))

    found = []
    for key, items in groups.items():
        dates = [item.spent_on for item in items]
        amounts = [item.amount for item in items]
        if key in already or key in dismissed or not _is_monthly(dates):
            continue
        if not _amount_steady(amounts) or dates[-1] < today - timedelta(days=45):
            continue
        usual = round(median(amounts), 2)
        day = round(median(d.day for d in dates))
        found.append(SubscriptionSuggestion(
            key=key,
            description=clean_name(items[-1].description),
            category=Counter(item.category for item in items).most_common(1)[0][0],
            amount=usual,
            amount_varies=max(amounts) - min(amounts) > 0.01,
            day_of_month=day,
            times=len(items),
            first_date=dates[0],
            last_date=dates[-1],
            next_due=next_due_after(dates[-1], day, today),
            yearly_cost=round(usual * 12, 2),
        ))
    return sorted(found, key=lambda s: -s.amount)


def dismiss(db: Session, user_id: int, key: str) -> None:
    exists = db.scalar(select(DismissedSuggestion.id).where(
        DismissedSuggestion.user_id == user_id, DismissedSuggestion.key == key))
    if exists is None:
        db.add(DismissedSuggestion(user_id=user_id, key=key))
        db.commit()


def accept(db: Session, user_id: int, suggestion: SubscriptionSuggestion) -> RecurringExpense:
    """Create the recurring expense. It starts at the NEXT payment, so the payments already
    in the expenses are not added a second time."""
    item = RecurringExpense(
        user_id=user_id, amount=suggestion.amount, category=suggestion.category,
        description=suggestion.description, day_of_month=suggestion.day_of_month,
        next_due=suggestion.next_due, active=True,
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return item
