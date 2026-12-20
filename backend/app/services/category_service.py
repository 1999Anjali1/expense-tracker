"""Categories: the 6 built-in ones plus the ones each user makes.

Expenses, recurring expenses and category budgets store the category NAME (a string), for
built-in and custom categories alike. So:
- renaming a custom category also renames it on all of the user's rows (one UPDATE per table)
- deleting one moves its expenses to another category the user chooses (default "Other")
Shared household expenses keep using only the built-in categories (both people must know them).
"""
from collections.abc import Iterable

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.models import (
    BUILTIN_STYLE,
    Category,
    CategoryBudget,
    CustomCategory,
    Expense,
    MerchantRule,
    RecurringExpense,
)
from app.schemas import CategoryIn, CategoryRead, CategoryUpdate

MAX_CUSTOM = 30
BUILTIN_NAMES = [category.value for category in Category]


class CategoryError(Exception):
    """A rule was broken (the message is shown to the user)."""


class UnknownCategory(Exception):
    pass


def custom_categories(db: Session, user_id: int) -> list[CustomCategory]:
    return list(db.scalars(select(CustomCategory).where(CustomCategory.user_id == user_id)
                           .order_by(CustomCategory.name)))


def get_custom(db: Session, user_id: int, category_id: int) -> CustomCategory | None:
    return db.scalar(select(CustomCategory).where(CustomCategory.id == category_id,
                                                  CustomCategory.user_id == user_id))


def all_names(db: Session, user_id: int) -> list[str]:
    """Every category the user can use: built-in first, then their own (hidden ones too)."""
    return BUILTIN_NAMES + [c.name for c in custom_categories(db, user_id)]


def names_to_show(db: Session, user_id: int, *in_use: Iterable[str]) -> list[str]:
    """Names for pages that list every category (budgets, month comparison): built-in ones,
    the user's visible ones, and any hidden one that still has data (`in_use`)."""
    used = {name for names in in_use for name in names}
    names = BUILTIN_NAMES + [c.name for c in custom_categories(db, user_id)
                             if not c.hidden or c.name in used]
    return names + sorted(used - set(names))     # e.g. an old name nobody has any more


def ensure_exist(db: Session, user_id: int, names: Iterable[str]) -> None:
    """Every name given must be a built-in category or one of this user's own."""
    wanted = set(names)
    if wanted - set(all_names(db, user_id)):
        raise UnknownCategory


def list_categories(db: Session, user_id: int) -> list[CategoryRead]:
    counts = dict(db.execute(select(Expense.category, func.count())
                             .where(Expense.user_id == user_id)
                             .group_by(Expense.category)).all())
    builtin = [CategoryRead(id=None, name=name, color=BUILTIN_STYLE[name][0],
                            icon=BUILTIN_STYLE[name][1], builtin=True, hidden=False,
                            expense_count=counts.get(name, 0))
               for name in BUILTIN_NAMES]
    custom = [CategoryRead(id=c.id, name=c.name, color=c.color, icon=c.icon, builtin=False,
                           hidden=c.hidden, expense_count=counts.get(c.name, 0))
              for c in custom_categories(db, user_id)]
    return builtin + custom


def _check_name_free(db: Session, user_id: int, name: str, except_id: int | None = None) -> None:
    """Names are unique per user, ignoring upper/lower case ("food" clashes with "Food")."""
    if name.casefold() in {n.casefold() for n in BUILTIN_NAMES}:
        raise CategoryError(f'"{name}" is a built-in category')
    for other in custom_categories(db, user_id):
        if other.id != except_id and other.name.casefold() == name.casefold():
            raise CategoryError(f'You already have a category called "{other.name}"')


def create(db: Session, user_id: int, data: CategoryIn) -> CustomCategory:
    if len(custom_categories(db, user_id)) >= MAX_CUSTOM:
        raise CategoryError(f"You can have at most {MAX_CUSTOM} of your own categories")
    _check_name_free(db, user_id, data.name)
    category = CustomCategory(user_id=user_id, name=data.name, color=data.color.lower(),
                              icon=data.icon)
    db.add(category)
    db.commit()
    db.refresh(category)
    return category


def _rename_everywhere(db: Session, user_id: int, old: str, new: str) -> None:
    """Change the category name on every row of this user that uses it."""
    for table in (Expense, RecurringExpense, CategoryBudget, MerchantRule):
        db.execute(update(table).where(table.user_id == user_id, table.category == old)
                   .values(category=new))


def change(db: Session, category: CustomCategory, data: CategoryUpdate) -> CustomCategory:
    """Rename / recolour / hide. A rename is applied to all of the user's expenses."""
    if data.name != category.name:
        _check_name_free(db, category.user_id, data.name, except_id=category.id)
        _rename_everywhere(db, category.user_id, category.name, data.name)
    category.name, category.color = data.name, data.color.lower()
    category.icon, category.hidden = data.icon, data.hidden
    db.commit()   # one transaction: the rename and the category change succeed or fail together
    db.refresh(category)
    return category


def remove(db: Session, category: CustomCategory, move_to: str) -> int:
    """Delete the category. Its expenses and recurring expenses move to `move_to`.
    Its budget limit is deleted. Returns how many expenses were moved."""
    user_id = category.user_id
    if move_to == category.name:
        raise CategoryError("Choose a different category to move the expenses to")
    try:
        ensure_exist(db, user_id, [move_to])
    except UnknownCategory:
        raise CategoryError(f'"{move_to}" is not one of your categories') from None
    moved = db.scalar(select(func.count()).select_from(Expense)
                      .where(Expense.user_id == user_id, Expense.category == category.name))
    db.execute(update(Expense).where(Expense.user_id == user_id,
                                     Expense.category == category.name)
               .values(category=move_to))
    db.execute(update(RecurringExpense).where(RecurringExpense.user_id == user_id,
                                              RecurringExpense.category == category.name)
               .values(category=move_to))
    db.execute(update(MerchantRule).where(MerchantRule.user_id == user_id,   # learned from SMS
                                          MerchantRule.category == category.name)
               .values(category=move_to))
    db.execute(delete(CategoryBudget).where(CategoryBudget.user_id == user_id,
                                            CategoryBudget.category == category.name))
    db.delete(category)
    db.commit()
    return moved or 0
