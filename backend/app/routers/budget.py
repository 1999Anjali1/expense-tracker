"""HTTP endpoints for the logged-in user's monthly budget."""
from fastapi import APIRouter

from app.dependencies import CurrentUser, DbSession
from app.schemas import BudgetIn, BudgetOut
from app.services import budget_service

router = APIRouter(prefix="/api/budget", tags=["budget"])


@router.get("", response_model=BudgetOut)
def read_budget(user: CurrentUser, db: DbSession):
    budget = budget_service.get_budget(db, user.id)
    if budget is None:
        return BudgetOut(monthly_amount=None)
    return BudgetOut(monthly_amount=budget.monthly_amount, carry_over=budget.carry_from is not None)


@router.put("", response_model=BudgetOut)
def update_budget(data: BudgetIn, user: CurrentUser, db: DbSession):
    budget = budget_service.set_budget(db, user.id, data)
    return BudgetOut(monthly_amount=budget.monthly_amount, carry_over=budget.carry_from is not None)
