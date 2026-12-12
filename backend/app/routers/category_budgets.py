"""HTTP endpoints for the monthly budget of each category. Every endpoint needs a logged-in user."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from app.dependencies import CurrentUser, DbSession
from app.models import Category
from app.routers.expenses import MONTH_PATTERN
from app.schemas import CategoryBudgetIn, CategoryBudgetOut, CategoryBudgetStatus
from app.services import category_budget_service

router = APIRouter(prefix="/api/category-budgets", tags=["category budgets"])


@router.get("", response_model=list[CategoryBudgetStatus])
def list_category_budgets(
    user: CurrentUser,
    db: DbSession,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
):
    """Every category with its limit, spent amount, percent used and level for one month."""
    month = month or date.today().strftime("%Y-%m")
    return category_budget_service.list_category_budgets(db, user.id, month)


@router.put("/{category}", response_model=CategoryBudgetOut)
def set_category_budget(category: Category, data: CategoryBudgetIn, user: CurrentUser,
                        db: DbSession):
    limit = category_budget_service.set_category_budget(db, user.id, category,
                                                        data.monthly_amount)
    return CategoryBudgetOut(category=category, monthly_amount=limit.monthly_amount)


@router.delete("/{category}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category_budget(category: Category, user: CurrentUser, db: DbSession) -> None:
    if not category_budget_service.delete_category_budget(db, user.id, category):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND,
                            detail="No budget is set for this category")
