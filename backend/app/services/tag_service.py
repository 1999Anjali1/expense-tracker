"""Tags: free labels on expenses ("trip-india", "work", "ramadan"), across categories.

A tag row exists only while at least one of the user's expenses uses it, so the list of
tags is always "what is in use". Renaming onto an existing tag merges the two.
"""
from datetime import date

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Expense, Tag, expense_tags
from app.schemas import TagSummary


class TagNotFound(Exception):
    pass


def get_or_create(db: Session, user_id: int, names: list[str]) -> list[Tag]:
    """The user's Tag rows for these names; missing ones are created (not committed yet)."""
    if not names:
        return []
    found = {tag.name: tag for tag in db.scalars(
        select(Tag).where(Tag.user_id == user_id, Tag.name.in_(names)))}
    for name in names:
        if name not in found:
            found[name] = Tag(user_id=user_id, name=name)
            db.add(found[name])
    return [found[name] for name in names]


def remove_unused(db: Session, user_id: int) -> None:
    """Delete the user's tags that no expense uses any more."""
    used = select(expense_tags.c.tag_id)
    db.execute(delete(Tag).where(Tag.user_id == user_id, Tag.id.not_in(used)))


def expense_ids_with_tag(user_id: int, name: str):
    """A subquery for filters: the ids of the user's expenses that have this tag."""
    return (select(expense_tags.c.expense_id)
            .join(Tag, Tag.id == expense_tags.c.tag_id)
            .where(Tag.user_id == user_id, Tag.name == name))


def summary(db: Session, user_id: int, date_from: date | None = None,
            date_to: date | None = None) -> list[TagSummary]:
    """Every tag in use, with how many expenses have it and their total. Biggest first."""
    total = func.sum(Expense.amount)
    query = (select(Tag.name, func.count(Expense.id), total)
             .join(expense_tags, expense_tags.c.tag_id == Tag.id)
             .join(Expense, Expense.id == expense_tags.c.expense_id)
             .where(Tag.user_id == user_id)
             .group_by(Tag.name)
             .order_by(total.desc(), Tag.name))
    if date_from is not None:
        query = query.where(Expense.spent_on >= date_from)
    if date_to is not None:
        query = query.where(Expense.spent_on <= date_to)
    return [TagSummary(name=name, count=count, total=round(amount, 2))
            for name, count, amount in db.execute(query)]


def _find(db: Session, user_id: int, name: str) -> Tag:
    tag = db.scalar(select(Tag).where(Tag.user_id == user_id, Tag.name == name))
    if tag is None:
        raise TagNotFound
    return tag


def rename(db: Session, user_id: int, old: str, new: str) -> None:
    """Rename a tag on all expenses. If the new name already exists, the two are merged."""
    tag = _find(db, user_id, old)
    if new == old:
        return
    target = db.scalar(select(Tag).where(Tag.user_id == user_id, Tag.name == new))
    if target is None:
        tag.name = new
    else:
        # Expenses that have only the old tag get the new one; then the old tag goes away
        already = select(expense_tags.c.expense_id).where(expense_tags.c.tag_id == target.id)
        moving = list(db.scalars(select(expense_tags.c.expense_id)
                                 .where(expense_tags.c.tag_id == tag.id,
                                        expense_tags.c.expense_id.not_in(already))))
        if moving:
            db.execute(expense_tags.insert(),
                       [{"expense_id": expense_id, "tag_id": target.id} for expense_id in moving])
        db.execute(delete(expense_tags).where(expense_tags.c.tag_id == tag.id))
        db.delete(tag)
    db.commit()
    db.expire_all()       # expenses already loaded in this session must re-read their tags


def remove(db: Session, user_id: int, name: str) -> None:
    """Take the tag off every expense (the expenses themselves stay)."""
    tag = _find(db, user_id, name)
    db.execute(delete(expense_tags).where(expense_tags.c.tag_id == tag.id))
    db.delete(tag)
    db.commit()
    db.expire_all()


def delete_all_for_user(db: Session, user_id: int) -> None:
    """For account deletion (works on SQLite too, where ON DELETE CASCADE is off)."""
    user_tags = select(Tag.id).where(Tag.user_id == user_id)
    db.execute(delete(expense_tags).where(expense_tags.c.tag_id.in_(user_tags)))
    db.execute(delete(Tag).where(Tag.user_id == user_id))
