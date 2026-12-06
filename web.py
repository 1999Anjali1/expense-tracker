"""Web version of the Smart Expense Tracker.

It reuses the SAME business logic (tracker.py, models.py, storage.py) as the
command-line app - only the user interface is different.

Run:   python3 -m uvicorn web:app --reload
Open:  http://127.0.0.1:8000        (dashboard)
       http://127.0.0.1:8000/docs   (interactive API docs)
"""
import os
from datetime import date
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from exceptions import ExpenseNotFoundError, InvalidExpenseError
from main import load_demo_data          # safe to import thanks to if __name__ == "__main__"
from models import Category
from storage import load, save

DATA_FILE = os.environ.get("DATA_FILE", "expenses.db")   # can be changed with an environment variable
MONTH_PATTERN = r"^\d{4}-\d{2}$"

app = FastAPI(title="Smart Expense Tracker API", version="1.0.0")

tracker = load(DATA_FILE)
if len(tracker) == 0:                     # first run: start with sample data
    load_demo_data(tracker)
    save(tracker, DATA_FILE)


# ---------- request models (validated automatically by Pydantic) ----------
class ExpenseIn(BaseModel):
    amount: float = Field(gt=0)
    category: Category
    description: str = Field(min_length=1, max_length=100)
    spent_on: date | None = None


class BudgetIn(BaseModel):
    monthly_budget: float = Field(gt=0)


def current_month() -> str:
    return date.today().strftime("%Y-%m")


# ---------- routes ----------
@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(Path(__file__).parent / "index.html")


@app.get("/api/categories")
def list_categories():
    return [c.value for c in Category]


@app.get("/api/expenses")
def list_expenses(category: Category | None = None,
                  month: str | None = Query(None, pattern=MONTH_PATTERN)):
    return [e.to_dict() for e in tracker.filter(category=category, month=month)]


@app.post("/api/expenses", status_code=201)
def add_expense(data: ExpenseIn):
    try:
        expense = tracker.add(data.amount, data.category, data.description, data.spent_on)
    except InvalidExpenseError as e:
        raise HTTPException(status_code=400, detail=str(e))
    save(tracker, DATA_FILE)
    month = expense.spent_on.strftime("%Y-%m")
    return {"expense": expense.to_dict(), "budget": tracker.budget_status(month)}


@app.put("/api/expenses/{expense_id}")
def update_expense(expense_id: int, data: ExpenseIn):
    try:
        expense = tracker.update(expense_id, data.amount, data.category,
                                 data.description, data.spent_on)
    except ExpenseNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except InvalidExpenseError as e:
        raise HTTPException(status_code=400, detail=str(e))
    save(tracker, DATA_FILE)
    month = expense.spent_on.strftime("%Y-%m")
    return {"expense": expense.to_dict(), "budget": tracker.budget_status(month)}


@app.delete("/api/expenses/{expense_id}", status_code=204)
def delete_expense(expense_id: int):
    try:
        tracker.remove(expense_id)
    except ExpenseNotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    save(tracker, DATA_FILE)


@app.get("/api/summary")
def summary(month: str | None = Query(None, pattern=MONTH_PATTERN)):
    month = month or current_month()
    return {
        "month": month,
        "by_category": {cat.value: amount for cat, amount in tracker.by_category(month).items()},
        "monthly_totals": tracker.monthly_totals(),
        "top_expenses": [e.to_dict() for e in tracker.top_expenses(3)],
        "budget": tracker.budget_status(month),
    }


@app.put("/api/budget")
def set_budget(data: BudgetIn):
    tracker.monthly_budget = data.monthly_budget
    save(tracker, DATA_FILE)
    return {"monthly_budget": tracker.monthly_budget}
