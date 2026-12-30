"""Email users a few days before their recurring expenses are due."""
from collections import defaultdict
from datetime import date, timedelta
from html import escape

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.config import settings
from app.email import Email, page, send_safely
from app.models import RecurringExpense, User


def reminder_email(user: User, items: list[RecurringExpense], app_url: str) -> Email:
    lines = [f"{item.next_due:%d %b}: {item.description} – {user.currency} {item.amount:,.2f}"
             for item in items]
    total = sum(item.amount for item in items)
    intro = "These recurring expenses are coming up:"
    return Email(
        to=user.email,
        subject=f"Coming up: {len(items)} bill(s), {user.currency} {total:,.2f}",
        text="\n".join([intro, "", *lines, "", f"See them: {app_url}/recurring"]),
        html=page("Bills coming up", [intro, "<br>".join(escape(line) for line in lines),
                                      f"Total: <strong>{user.currency} {total:,.2f}</strong>"],
                  ("Open Recurring", f"{app_url}/recurring")),
    )


def send_bill_reminders(db: Session, today: date, app_url: str) -> int:
    """One email per user listing what is due in the next few days. Returns emails sent.

    Each bill is reminded once per due date (`reminded_for`). If sending fails, nothing is
    marked, so the next run tries again.
    """
    until = today + timedelta(days=settings.reminder_days_before)
    rows = db.execute(
        select(RecurringExpense, User)
        .join(User, User.id == RecurringExpense.user_id)
        .where(User.bill_reminders.is_(True), RecurringExpense.active.is_(True),
               RecurringExpense.next_due >= today, RecurringExpense.next_due <= until,
               or_(RecurringExpense.reminded_for.is_(None),
                   RecurringExpense.reminded_for != RecurringExpense.next_due))
        .order_by(RecurringExpense.next_due)
    ).all()
    by_user: dict[int, tuple[User, list[RecurringExpense]]] = {}
    grouped: dict[int, list[RecurringExpense]] = defaultdict(list)
    for item, user in rows:
        by_user[user.id] = (user, grouped[user.id])
        grouped[user.id].append(item)

    sent = 0
    for user, items in by_user.values():
        if send_safely(reminder_email(user, items, app_url)):
            for item in items:
                item.reminded_for = item.next_due
            db.commit()
            sent += 1
    return sent
