"""Fill the database with demo data.

Run the migrations first:  alembic upgrade head
Then:                      python -m app.seed
"""
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Category, Expense
from app.schemas import ExpenseCreate
from app.services import budget_service, expense_service

SAMPLES = [
    (1200, Category.BILLS, "Apartment electricity & water", 2),
    (85.5, Category.FOOD, "Lulu groceries", 3),
    (45, Category.TRANSPORT, "Karwa taxi", 5),
    (320, Category.SHOPPING, "Winter clothes", 8),
    (150, Category.HEALTH, "Pharmacy", 10),
    (60.75, Category.FOOD, "Dinner with friends", 12),
    (200, Category.BILLS, "Mobile and internet", 15),
]


def add(db: Session, amount: float, category: Category, text: str, when: date) -> None:
    data = ExpenseCreate(amount=amount, category=category, description=text, spent_on=when)
    expense_service.create_expense(db, data)


def seed() -> None:
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Expense)):
            print("The database already has expenses - nothing added.")
            return
        today = date.today()
        last_month = today.replace(day=1) - timedelta(days=1)
        for amount, category, text, day in SAMPLES:
            add(db, amount, category, text, last_month.replace(day=day))
            add(db, amount * 1.1, category, text, today.replace(day=min(day, today.day)))
        budget_service.set_budget(db, 2500)
        print(f"Added {len(SAMPLES) * 2} demo expenses and a monthly budget of 2500.")


if __name__ == "__main__":
    seed()
