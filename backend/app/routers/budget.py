"""HTTP endpoints for the monthly budget."""
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import BudgetIn, BudgetOut
from app.services import budget_service

router = APIRouter(prefix="/api/budget", tags=["budget"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("", response_model=BudgetOut)
def read_budget(db: DbSession):
    return BudgetOut(monthly_amount=budget_service.get_budget(db))


@router.put("", response_model=BudgetOut)
def update_budget(data: BudgetIn, db: DbSession):
    return BudgetOut(monthly_amount=budget_service.set_budget(db, data.monthly_amount))
