"""Create a demo user with demo data.

Run the migrations first:  alembic upgrade head
Then:                      python -m app.seed
Log in with:               demo@example.com / demo12345
"""
from datetime import date, timedelta

from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import Category
from app.schemas import ExpenseCreate, UserCreate
from app.services import budget_service, expense_service, user_service

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo12345"

SAMPLES = [
    (1200, Category.BILLS, "Apartment electricity & water", 2),
    (85.5, Category.FOOD, "Lulu groceries", 3),
    (45, Category.TRANSPORT, "Karwa taxi", 5),
    (320, Category.SHOPPING, "Winter clothes", 8),
    (150, Category.HEALTH, "Pharmacy", 10),
    (60.75, Category.FOOD, "Dinner with friends", 12),
    (200, Category.BILLS, "Mobile and internet", 15),
]


def add(db: Session, user_id: int, amount: float, category: Category, text: str,
        when: date) -> None:
    data = ExpenseCreate(amount=amount, category=category, description=text, spent_on=when)
    expense_service.create_expense(db, user_id, data)


def seed() -> None:
    with SessionLocal() as db:
        if user_service.get_user_by_email(db, DEMO_EMAIL):
            print(f"The demo user already exists - log in with {DEMO_EMAIL} / {DEMO_PASSWORD}")
            return
        user = user_service.create_user(db, UserCreate(email=DEMO_EMAIL, password=DEMO_PASSWORD))
        today = date.today()
        last_month = today.replace(day=1) - timedelta(days=1)
        for amount, category, text, day in SAMPLES:
            add(db, user.id, amount, category, text, last_month.replace(day=day))
            add(db, user.id, amount * 1.1, category, text, today.replace(day=min(day, today.day)))
        budget_service.set_budget(db, user.id, 2500)
        print(f"Created {DEMO_EMAIL} / {DEMO_PASSWORD} with {len(SAMPLES) * 2} demo expenses.")


if __name__ == "__main__":
    seed()
