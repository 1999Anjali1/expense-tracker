"""Split one receipt across categories (e.g. Lulu 500 = Food 300 + Shopping 150 + Health 50).

Each part is saved as a normal expense with its own category, and all parts share one
`split_id`. Because they are normal expenses, the dashboard, budgets, reports, search and
CSV export count them correctly without any change.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Expense, Receipt
from app.schemas import ExpenseRead, SplitIn, SplitRead
from app.services import tag_service


def get_parts(db: Session, user_id: int, split_id: str) -> list[Expense]:
    """The parts of one split receipt (empty if it does not exist or is someone else's)."""
    return list(db.scalars(select(Expense)
                           .where(Expense.user_id == user_id, Expense.split_id == split_id)
                           .order_by(Expense.id)))


def to_read(parts: list[Expense]) -> SplitRead:
    first = parts[0]
    return SplitRead(
        split_id=first.split_id or "", description=first.description, spent_on=first.spent_on,
        account_id=first.account_id, tags=first.tags,
        total=round(sum(part.amount for part in parts), 2),
        parts=[ExpenseRead.model_validate(part) for part in parts],
    )


def _add_parts(db: Session, user_id: int, split_id: str, data: SplitIn) -> None:
    tags = tag_service.get_or_create(db, user_id, data.tags)     # the same tags on every part
    for part in data.parts:
        db.add(Expense(user_id=user_id, amount=part.amount, category=part.category,
                       description=data.description, spent_on=data.spent_on,
                       account_id=data.account_id, split_id=split_id, tag_list=list(tags)))


def create(db: Session, user_id: int, data: SplitIn) -> SplitRead:
    split_id = uuid.uuid4().hex
    _add_parts(db, user_id, split_id, data)
    db.commit()
    return to_read(get_parts(db, user_id, split_id))


def replace(db: Session, parts: list[Expense], data: SplitIn) -> SplitRead:
    """Save the receipt again with new parts (same split id), in one transaction."""
    user_id, split_id = parts[0].user_id, parts[0].split_id or ""
    photo = next((part.receipt for part in parts if part.receipt is not None), None)
    kept = None
    if photo is not None:
        kept = Receipt(user_id=photo.user_id, content_type=photo.content_type, size=photo.size,
                       original_name=photo.original_name, data=photo.data)   # read the bytes now
    for part in parts:
        db.delete(part)
    db.flush()
    _add_parts(db, user_id, split_id, data)
    db.flush()
    if kept is not None:                       # the receipt photo stays with the first line
        first = get_parts(db, user_id, split_id)[0]
        first.receipt = kept
        db.flush()
    tag_service.remove_unused(db, user_id)
    db.commit()
    return to_read(get_parts(db, user_id, split_id))


def delete(db: Session, parts: list[Expense]) -> None:
    """Delete every part of the receipt."""
    user_id = parts[0].user_id
    for part in parts:
        db.delete(part)
    db.flush()
    tag_service.remove_unused(db, user_id)
    db.commit()
