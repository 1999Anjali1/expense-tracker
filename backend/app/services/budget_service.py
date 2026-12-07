"""Business logic for the monthly budget."""
from sqlalchemy.orm import Session

from app.models import Budget
from app.schemas import BudgetLevel, BudgetStatus

WARNING_PERCENT = 80


def get_budget(db: Session) -> float | None:
    budget = db.get(Budget, 1)
    return budget.monthly_amount if budget else None


def set_budget(db: Session, amount: float) -> float:
    budget = db.get(Budget, 1)
    if budget is None:
        budget = Budget(id=1, monthly_amount=amount)
        db.add(budget)
    else:
        budget.monthly_amount = amount
    db.commit()
    return budget.monthly_amount


def budget_status(spent: float, budget: float | None) -> BudgetStatus:
    """Pure function (no database): easy to test on its own."""
    if not budget:
        return BudgetStatus(budget=None, spent=spent, remaining=None, percent=None,
                            level=BudgetLevel.NO_BUDGET)
    percent = round(spent / budget * 100, 1)
    if percent > 100:
        level = BudgetLevel.OVER_BUDGET
    elif percent >= WARNING_PERCENT:
        level = BudgetLevel.WARNING
    else:
        level = BudgetLevel.OK
    return BudgetStatus(budget=budget, spent=spent, remaining=round(budget - spent, 2),
                        percent=percent, level=level)
