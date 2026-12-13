"""HTTP endpoints for income. Every endpoint needs a logged-in user."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import CurrentUser, DbSession
from app.models import Income, IncomeSource
from app.routers.accounts import check_accounts
from app.routers.expenses import MONTH_PATTERN
from app.schemas import IncomeCreate, IncomeRead, IncomeUpdate
from app.services import income_service

router = APIRouter(prefix="/api/income", tags=["income"])


def get_income_or_404(income_id: int, user: CurrentUser, db: DbSession) -> Income:
    income = income_service.get_income(db, user.id, income_id)
    if income is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Income not found")
    return income


FoundIncome = Annotated[Income, Depends(get_income_or_404)]


@router.get("/sources", response_model=list[str])
def list_sources():
    """Public: the list of income sources."""
    return [source.value for source in IncomeSource]


@router.get("", response_model=list[IncomeRead])
def list_income(
    user: CurrentUser,
    db: DbSession,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
):
    return income_service.list_income(db, user.id, month)


@router.get("/{income_id}", response_model=IncomeRead)
def read_income(income: FoundIncome):
    return income


@router.post("", response_model=IncomeRead, status_code=status.HTTP_201_CREATED)
def create_income(data: IncomeCreate, user: CurrentUser, db: DbSession):
    check_accounts(db, user.id, data.account_id)
    return income_service.create_income(db, user.id, data)


@router.put("/{income_id}", response_model=IncomeRead)
def update_income(data: IncomeUpdate, income: FoundIncome, user: CurrentUser, db: DbSession):
    check_accounts(db, user.id, data.account_id)
    return income_service.update_income(db, income, data)


@router.delete("/{income_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_income(income: FoundIncome, db: DbSession) -> None:
    income_service.delete_income(db, income)
