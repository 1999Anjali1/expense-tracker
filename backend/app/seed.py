"""Create a demo user with demo data.

Run the migrations first:  alembic upgrade head
Then:                      python -m app.seed
Log in with:               demo@example.com / demo12345

Safe to run again: it only adds what is missing.
"""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Category, CategoryBudget, IncomeSource
from app.schemas import ExpenseCreate, IncomeCreate, UserCreate
from app.services import (
    budget_service,
    category_budget_service,
    expense_service,
    income_service,
    user_service,
)

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo12345"

EXPENSES = [
    (1200, Category.BILLS, "Apartment electricity & water", 2),
    (85.5, Category.FOOD, "Lulu groceries", 3),
    (45, Category.TRANSPORT, "Karwa taxi", 5),
    (320, Category.SHOPPING, "Winter clothes", 8),
    (150, Category.HEALTH, "Pharmacy", 10),
    (60.75, Category.FOOD, "Dinner with friends", 12),
    (200, Category.BILLS, "Mobile and internet", 15),
]


def add_expenses(db: Session, user_id: int, today: date, last_month: date) -> None:
    for amount, category, text, day in EXPENSES:
        for when, factor in ((last_month.replace(day=day), 1.0),
                             (today.replace(day=min(day, today.day)), 1.1)):
            data = ExpenseCreate(amount=amount * factor, category=category, description=text,
                                 spent_on=when)
            expense_service.create_expense(db, user_id, data)


def add_income(db: Session, user_id: int, today: date, last_month: date) -> None:
    for when in (last_month.replace(day=1), today.replace(day=1)):
        salary = IncomeCreate(amount=4500, source=IncomeSource.SALARY,
                              description="Monthly salary", received_on=when)
        income_service.create_income(db, user_id, salary)
    freelance = IncomeCreate(amount=600, source=IncomeSource.FREELANCE,
                             description="Website project", received_on=last_month.replace(day=20))
    income_service.create_income(db, user_id, freelance)


def add_category_budgets(db: Session, user_id: int) -> None:
    limits = [(Category.FOOD, 800), (Category.BILLS, 1500), (Category.SHOPPING, 400)]
    for category, amount in limits:
        category_budget_service.set_category_budget(db, user_id, category, amount)


def seed() -> None:
    today = date.today()
    last_month = today.replace(day=1) - timedelta(days=1)
    with SessionLocal() as db:
        user = user_service.get_user_by_email(db, DEMO_EMAIL)
        if user is None:
            account = UserCreate(email=DEMO_EMAIL, password=DEMO_PASSWORD)
            user = user_service.create_user(db, account)
            add_expenses(db, user.id, today, last_month)
            budget_service.set_budget(db, user.id, 2500)
            print(f"Created {DEMO_EMAIL} / {DEMO_PASSWORD} with {len(EXPENSES) * 2} demo expenses.")
        else:
            print(f"The demo user already exists ({DEMO_EMAIL} / {DEMO_PASSWORD}).")

        if not income_service.list_income(db, user.id):
            add_income(db, user.id, today, last_month)
            print("Added demo income (salary and freelance).")

        has_limits = db.scalar(select(CategoryBudget.id).where(CategoryBudget.user_id == user.id))
        if has_limits is None:
            add_category_budgets(db, user.id)
            print("Added demo budgets per category (Food, Bills, Shopping).")


if __name__ == "__main__":
    seed()
