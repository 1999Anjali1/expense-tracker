"""Loan / debt planner: how long until debt-free, and how much interest, for 3 ways to pay.

- minimum: pay only the monthly payment of each loan
- avalanche: pay the minimums, put the EXTRA money on the loan with the highest interest rate
  (saves the most interest)
- snowball: the same, but the extra goes to the SMALLEST balance first (quick wins that keep
  people motivated)
When a loan is paid off, its monthly payment rolls over to the next target loan.

Pure functions (no database), simulated month by month, in cents (no rounding drift).
"""
from dataclasses import dataclass, field
from typing import Literal

Strategy = Literal["minimum", "avalanche", "snowball"]
MAX_MONTHS = 600          # 50 years: longer means the payments never pay the loan off


@dataclass
class LoanInput:
    id: int
    name: str
    balance: float           # still owed
    annual_rate: float       # % per year, e.g. 7.5
    payment: float           # monthly payment


@dataclass
class PlanResult:
    strategy: Strategy
    months: int | None                   # None = never paid off with these payments
    total_interest: float
    total_paid: float
    order: list[int] = field(default_factory=list)          # loan ids, in payoff order
    payoff_month: dict[int, int] = field(default_factory=dict)  # loan id -> month number
    balances: list[float] = field(default_factory=list)     # total owed after each month


def _cents(amount: float) -> int:
    return round(amount * 100)


def simulate(loans: list[LoanInput], extra: float = 0,
             strategy: Strategy = "minimum") -> PlanResult:
    owed = {loan.id: _cents(loan.balance) for loan in loans}
    rate = {loan.id: loan.annual_rate / 100 / 12 for loan in loans}
    minimum = {loan.id: _cents(loan.payment) for loan in loans}
    by_id = {loan.id: loan for loan in loans}
    budget_extra = _cents(extra) if strategy != "minimum" else 0

    def target_order() -> list[int]:
        open_ids = [i for i in owed if owed[i] > 0]
        if strategy == "avalanche":
            return sorted(open_ids, key=lambda i: (-by_id[i].annual_rate, owed[i]))
        return sorted(open_ids, key=lambda i: (owed[i], -by_id[i].annual_rate))   # snowball

    result = PlanResult(strategy=strategy, months=None, total_interest=0, total_paid=0)
    interest_total = paid_total = 0
    freed = 0                      # payments of loans already paid off (they roll over)
    for month in range(1, MAX_MONTHS + 1):
        if not any(owed.values()):
            break
        # 1. interest is added
        for i in owed:
            if owed[i] > 0:
                interest = round(owed[i] * rate[i])
                owed[i] += interest
                interest_total += interest
        # 2. the minimum payments
        spare = budget_extra + (freed if strategy != "minimum" else 0)
        for i in owed:
            if owed[i] > 0:
                pay = min(minimum[i], owed[i])
                owed[i] -= pay
                paid_total += pay
                spare += minimum[i] - pay if strategy != "minimum" else 0
        # 3. the extra money, to the target loans in order
        for i in target_order() if strategy != "minimum" else []:
            if spare <= 0:
                break
            pay = min(spare, owed[i])
            owed[i] -= pay
            paid_total += pay
            spare -= pay
        # 4. loans paid off this month: remember when, and free their payment
        for i in owed:
            if owed[i] == 0 and i not in result.payoff_month:
                result.payoff_month[i] = month
                result.order.append(i)
                freed += minimum[i]
        result.balances.append(sum(owed.values()) / 100)
        if not any(owed.values()):
            result.months = month
            break
    result.total_interest = interest_total / 100
    result.total_paid = paid_total / 100
    return result


def never_paid_off(loan: LoanInput) -> bool:
    """The monthly payment does not even cover the interest."""
    return _cents(loan.payment) <= round(_cents(loan.balance) * loan.annual_rate / 100 / 12)
