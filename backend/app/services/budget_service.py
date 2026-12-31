"""Business logic for the monthly budget (one per user), and for carrying unspent money over.

Carrying over ("carry_from" is set): what is left at the end of a month is added to the next
month's budget. A month that went over budget carries nothing; it does not make the next month
smaller. Nothing is stored per month: the carried money is worked out from the expenses, so
correcting an old expense corrects it too.
"""
from datetime import date, timedelta

from sqlalchemy import extract, func, select
from sqlalchemy.orm import Session

from app.models import Budget, CategoryBudget, Expense
from app.schemas import BudgetIn, BudgetLevel, BudgetStatus
from app.services.expense_service import month_range

WARNING_PERCENT = 80


def next_month(month: str) -> str:
    year, number = int(month[:4]), int(month[5:7])
    return f"{year + number // 12:04d}-{number % 12 + 1:02d}"


def this_month() -> str:
    """One day ahead of the server's date: east of it the new month has already begun."""
    return (date.today() + timedelta(days=1)).strftime("%Y-%m")


def carried_into(month: str, amount: float, carry_from: str | None, base: float,
                 spent: dict[str, float]) -> float:
    """Pure function: the unspent money that `month` gets from the months before it.
    `base` is what was carried into `carry_from` itself; `spent` is the spending per month."""
    if carry_from is None or month < carry_from:
        return 0
    carried, current = base, carry_from
    while current < month:
        carried = max(0, round(carried + amount - spent.get(current, 0), 2))
        current = next_month(current)
    return carried


def spent_per_month(db: Session, user_id: int, first: str, before: str,
                    category: str | None = None) -> dict[str, float]:
    """{"2026-11": 350.5, ...} from month `first` up to (not including) month `before`."""
    year, month = extract("year", Expense.spent_on), extract("month", Expense.spent_on)
    query = (select(year, month, func.sum(Expense.amount))
             .where(Expense.user_id == user_id, Expense.spent_on >= month_range(first)[0],
                    Expense.spent_on < month_range(before)[0])
             .group_by(year, month))
    if category is not None:
        query = query.where(Expense.category == category)
    return {f"{int(y):04d}-{int(m):02d}": round(total, 2)
            for y, m, total in db.execute(query).all()}


def carried_over(db: Session, budget: Budget | CategoryBudget, month: str) -> float:
    """What this budget gets from earlier months. Months still to come get nothing yet:
    the month before them is not over, so nobody knows what will be left."""
    if budget.carry_from is None or month < budget.carry_from or month > this_month():
        return 0
    category = budget.category if isinstance(budget, CategoryBudget) else None
    spent = (spent_per_month(db, budget.user_id, budget.carry_from, month, category)
             if month > budget.carry_from else {})
    return carried_into(month, budget.monthly_amount, budget.carry_from, budget.carry_base, spent)


def apply(db: Session, budget: Budget | CategoryBudget, data: BudgetIn) -> None:
    """Change the amount and / or the carrying over, as seen in the user's current month.

    With a new amount, the money carried into this month is kept as it is (`carry_base`), so
    the old months are not worked out again with an amount they never had.
    """
    month = min(data.month or this_month(), this_month())
    if budget.carry_from is not None and data.monthly_amount != budget.monthly_amount \
            and month > budget.carry_from:
        budget.carry_base = carried_over(db, budget, month)
        budget.carry_from = month
    budget.monthly_amount = data.monthly_amount
    if data.carry_over is False:
        budget.carry_from, budget.carry_base = None, 0
    elif data.carry_over and budget.carry_from is None:
        budget.carry_from, budget.carry_base = month, 0


def get_budget(db: Session, user_id: int) -> Budget | None:
    return db.scalar(select(Budget).where(Budget.user_id == user_id))


def set_budget(db: Session, user_id: int, data: BudgetIn) -> Budget:
    budget = get_budget(db, user_id)
    if budget is None:
        budget = Budget(user_id=user_id, monthly_amount=data.monthly_amount, carry_base=0)
        db.add(budget)
    apply(db, budget, data)
    db.commit()
    return budget


def status_of(db: Session, budget: Budget | CategoryBudget | None, spent: float,
              month: str) -> BudgetStatus:
    if budget is None:
        return budget_status(spent, None)
    return budget_status(spent, budget.monthly_amount, carried_over(db, budget, month),
                         budget.carry_from is not None)


def budget_status(spent: float, amount: float | None, carried: float = 0,
                  carry_over: bool = False) -> BudgetStatus:
    """Pure function (no database): easy to test on its own."""
    if not amount:
        return BudgetStatus(budget=None, spent=spent, remaining=None, percent=None,
                            level=BudgetLevel.NO_BUDGET)
    budget = round(amount + carried, 2)
    percent = round(spent / budget * 100, 1)
    if percent > 100:
        level = BudgetLevel.OVER_BUDGET
    elif percent >= WARNING_PERCENT:
        level = BudgetLevel.WARNING
    else:
        level = BudgetLevel.OK
    return BudgetStatus(budget=budget, spent=spent, remaining=round(budget - spent, 2),
                        percent=percent, level=level, monthly_amount=amount,
                        carried_over=carried, carry_over=carry_over)
