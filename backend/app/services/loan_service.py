"""Loans: saving them, and the payoff plan (see loan_planner for the maths)."""
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Loan
from app.schemas import LoanIn, LoanPlan, LoanRead, StrategyResult
from app.services.loan_planner import (
    LoanInput,
    PlanResult,
    Strategy,
    never_paid_off,
    simulate,
)
from app.services.recurring_service import next_month


def _as_input(loan: Loan) -> LoanInput:
    return LoanInput(id=loan.id, name=loan.name, balance=loan.balance,
                     annual_rate=loan.annual_rate, payment=loan.monthly_payment)


def to_read(loan: Loan) -> LoanRead:
    alone = _as_input(loan)
    return LoanRead(id=loan.id, name=loan.name, balance=loan.balance,
                    annual_rate=loan.annual_rate, monthly_payment=loan.monthly_payment,
                    payoff_months=simulate([alone]).months,
                    covers_interest=not never_paid_off(alone))


def list_loans(db: Session, user_id: int) -> list[Loan]:
    return list(db.scalars(select(Loan).where(Loan.user_id == user_id).order_by(Loan.id)))


def get_loan(db: Session, user_id: int, loan_id: int) -> Loan | None:
    return db.scalar(select(Loan).where(Loan.id == loan_id, Loan.user_id == user_id))


def save(db: Session, user_id: int, data: LoanIn, loan: Loan | None = None) -> Loan:
    loan = loan or Loan(user_id=user_id)
    for name, value in data.model_dump().items():
        setattr(loan, name, value)
    db.add(loan)
    db.commit()
    db.refresh(loan)
    return loan


def delete(db: Session, loan: Loan) -> None:
    db.delete(loan)
    db.commit()


def _month_after(months: int | None, today: date) -> date | None:
    """The 1st of the month in which the last payment is made."""
    if months is None:
        return None
    when = today.replace(day=1)
    for _ in range(months):
        when = next_month(when, 1)
    return when


def plan(db: Session, user_id: int, extra: float, today: date) -> LoanPlan:
    loans = list_loans(db, user_id)
    inputs = [_as_input(loan) for loan in loans]
    names = {loan.id: loan.name for loan in loans}
    strategies_all: tuple[Strategy, ...] = ("minimum", "avalanche", "snowball")
    results = {s: simulate(inputs, extra, s) for s in strategies_all}
    base = results["minimum"]

    def as_result(result: PlanResult) -> StrategyResult:
        saved_months = (base.months - result.months
                        if base.months is not None and result.months is not None else None)
        return StrategyResult(
            strategy=result.strategy,
            months=result.months,
            debt_free_on=_month_after(result.months, today),
            total_interest=result.total_interest,
            interest_saved=round(base.total_interest - result.total_interest, 2),
            months_saved=saved_months,
            order=[names[i] for i in result.order],
            balances=result.balances,
        )

    strategies = [as_result(results[s]) for s in strategies_all]
    # The plan that is debt-free soonest; on a tie, the one with less interest (avalanche)
    finished = [s for s in strategies[1:] if s.months is not None] if extra > 0 else []
    recommended = min(finished, key=lambda s: (s.months, s.total_interest)).strategy \
        if finished else "minimum"
    return LoanPlan(
        extra=extra,
        monthly_total=round(sum(loan.monthly_payment for loan in loans) + extra, 2),
        total_owed=round(sum(loan.balance for loan in loans), 2),
        strategies=strategies,
        recommended=recommended,
    )
