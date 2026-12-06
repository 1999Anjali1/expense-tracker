"""Business logic - like an Angular service. No input() or print() here, so it is easy to test."""
from collections import defaultdict
from datetime import date
from typing import Iterator

from exceptions import ExpenseNotFoundError
from models import Category, Expense
from utils import log_action

WARNING_LEVEL = 80  # percent of budget that triggers a warning


class ExpenseTracker:
    def __init__(self, monthly_budget: float = 0.0, expenses: list[Expense] | None = None):
        self.monthly_budget = monthly_budget
        self._expenses: list[Expense] = expenses or []   # never use [] as a default argument

    # ----- dunder methods: let us use len(tracker) and "for e in tracker" -----
    def __len__(self) -> int:
        return len(self._expenses)

    def __iter__(self) -> Iterator[Expense]:
        return iter(self._expenses)

    # ----- create / read / delete -----
    def _next_id(self) -> int:
        return max((e.id for e in self._expenses), default=0) + 1

    @log_action
    def add(self, amount: float, category: Category, description: str,
            spent_on: date | None = None) -> Expense:
        expense = Expense(amount=amount, category=category, description=description,
                          spent_on=spent_on or date.today(), id=self._next_id())
        self._expenses.append(expense)
        return expense

    def get(self, expense_id: int) -> Expense:
        for expense in self._expenses:
            if expense.id == expense_id:
                return expense
        raise ExpenseNotFoundError(f"No expense with id {expense_id}")

    @log_action
    def remove(self, expense_id: int) -> Expense:
        expense = self.get(expense_id)
        self._expenses.remove(expense)
        return expense

    @log_action
    def update(self, expense_id: int, amount: float, category: Category, description: str,
               spent_on: date | None = None) -> Expense:
        """Replace an expense's details. The new data is validated before anything changes."""
        old = self.get(expense_id)                      # raises ExpenseNotFoundError if missing
        updated = Expense(amount=amount, category=category, description=description,
                          spent_on=spent_on or old.spent_on, id=expense_id)
        self._expenses[self._expenses.index(old)] = updated
        return updated

    # ----- queries and reports -----
    def filter(self, category: Category | None = None, month: str | None = None) -> list[Expense]:
        """Filter by category and/or month ('YYYY-MM'). Result is sorted by date."""
        result = [
            e for e in self._expenses
            if (category is None or e.category == category)
            and (month is None or e.spent_on.strftime("%Y-%m") == month)
        ]
        return sorted(result, key=lambda e: e.spent_on)

    @staticmethod
    def total(expenses: list[Expense]) -> float:
        return round(sum(e.amount for e in expenses), 2)

    def by_category(self, month: str | None = None) -> dict[Category, float]:
        """Total per category, biggest first."""
        totals: dict[Category, float] = defaultdict(float)
        for e in self.filter(month=month):
            totals[e.category] += e.amount
        ordered = sorted(totals.items(), key=lambda item: item[1], reverse=True)
        return {cat: round(amount, 2) for cat, amount in ordered}

    def monthly_totals(self) -> dict[str, float]:
        totals: dict[str, float] = defaultdict(float)
        for e in self._expenses:
            totals[e.spent_on.strftime("%Y-%m")] += e.amount
        return {month: round(amount, 2) for month, amount in sorted(totals.items())}

    def top_expenses(self, n: int = 3) -> list[Expense]:
        return sorted(self._expenses, key=lambda e: e.amount, reverse=True)[:n]

    def search(self, keyword: str) -> Iterator[Expense]:
        """Generator: yields matching expenses one at a time."""
        keyword = keyword.lower()
        for e in self._expenses:
            if keyword in e.description.lower():
                yield e

    def budget_status(self, month: str) -> dict:
        spent = self.total(self.filter(month=month))
        if self.monthly_budget <= 0:
            return {"spent": spent, "budget": 0, "remaining": None,
                    "percent": None, "status": "NO BUDGET SET"}
        percent = spent / self.monthly_budget * 100
        if percent > 100:
            status = "OVER BUDGET"
        elif percent >= WARNING_LEVEL:
            status = "WARNING"
        else:
            status = "OK"
        return {"spent": spent, "budget": self.monthly_budget,
                "remaining": round(self.monthly_budget - spent, 2),
                "percent": round(percent, 1), "status": status}
