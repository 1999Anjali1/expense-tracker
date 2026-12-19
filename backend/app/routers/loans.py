"""HTTP endpoints for loans and the debt payoff plan."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.dependencies import CurrentUser, DbSession
from app.models import Loan
from app.schemas import LoanIn, LoanPlan, LoanRead
from app.services import loan_service

router = APIRouter(prefix="/api/loans", tags=["loans"])
MAX_LOANS = 20


def get_loan_or_404(loan_id: int, user: CurrentUser, db: DbSession) -> Loan:
    loan = loan_service.get_loan(db, user.id, loan_id)
    if loan is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Loan not found")
    return loan


FoundLoan = Annotated[Loan, Depends(get_loan_or_404)]


@router.get("", response_model=list[LoanRead])
def list_loans(user: CurrentUser, db: DbSession):
    return [loan_service.to_read(loan) for loan in loan_service.list_loans(db, user.id)]


@router.get("/plan", response_model=LoanPlan)
def payoff_plan(user: CurrentUser, db: DbSession,
                extra: Annotated[float, Query(ge=0, le=10_000_000)] = 0):
    """Debt-free date and interest when paying only the minimums, or putting `extra` money
    each month on the highest rate first (avalanche) or the smallest balance first (snowball)."""
    return loan_service.plan(db, user.id, extra, date.today())


@router.post("", response_model=LoanRead, status_code=status.HTTP_201_CREATED)
def create_loan(data: LoanIn, user: CurrentUser, db: DbSession):
    if len(loan_service.list_loans(db, user.id)) >= MAX_LOANS:
        raise HTTPException(status_code=409, detail=f"You can have at most {MAX_LOANS} loans")
    return loan_service.to_read(loan_service.save(db, user.id, data))


@router.put("/{loan_id}", response_model=LoanRead)
def update_loan(data: LoanIn, loan: FoundLoan, user: CurrentUser, db: DbSession):
    """Change a loan, e.g. the balance after a payment."""
    return loan_service.to_read(loan_service.save(db, user.id, data, loan))


@router.delete("/{loan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_loan(loan: FoundLoan, db: DbSession) -> None:
    loan_service.delete(db, loan)
