"""Create a demo user with demo data.

Run the migrations first:  alembic upgrade head
Then:                      python -m app.seed
Log in with:               demo@example.com / demo12345

Safe to run again: it only adds what is missing.
"""
from datetime import date, timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import (
    Account,
    AccountKind,
    Category,
    CategoryBudget,
    Expense,
    Income,
    IncomeSource,
    RecurringExpense,
    SavingsGoal,
)
from app.schemas import (
    AccountIn,
    CategoryIn,
    ContributionIn,
    ExpenseCreate,
    GoalCreate,
    IncomeCreate,
    LoanIn,
    RecurringCreate,
    SettlementIn,
    SharedExpenseIn,
    TransferIn,
    UserCreate,
)
from app.services import (
    account_service,
    budget_service,
    category_budget_service,
    category_service,
    expense_service,
    goal_service,
    household_service,
    income_service,
    loan_service,
    recurring_service,
    user_service,
)

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo12345"
PARTNER_EMAIL = "partner@example.com"   # a second demo login, to show the shared household

EXPENSES = [
    (1200, Category.BILLS, "Apartment electricity & water", 2),
    (85.5, Category.FOOD, "Lulu groceries", 3),
    (45, Category.TRANSPORT, "Karwa taxi", 5),
    (320, Category.SHOPPING, "Winter clothes", 8),
    (150, Category.HEALTH, "Pharmacy", 10),
    (60.75, Category.FOOD, "Dinner with friends", 12),
    (200, Category.BILLS, "Mobile and internet", 15),
]

# A few tags, to show them on the Expenses page
DEMO_TAGS = {
    "Dinner with friends": ["friends"],
    "Karwa taxi": ["work"],
    "Winter clothes": ["family", "winter"],
}


def add_expenses(db: Session, user_id: int, today: date, last_month: date) -> None:
    for amount, category, text, day in EXPENSES:
        for when, factor in ((last_month.replace(day=day), 1.0),
                             (today.replace(day=min(day, today.day)), 1.1)):
            data = ExpenseCreate(amount=amount * factor, category=category, description=text,
                                 spent_on=when, tags=DEMO_TAGS.get(text, []))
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


def add_recurring(db: Session, user_id: int, today: date) -> None:
    """Two monthly items that start next month, so they do not change this month's numbers."""
    first_of_next = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    items = [(45, Category.OTHER, "Netflix subscription", 5),
             (250, Category.HEALTH, "Gym membership", 10)]
    for amount, category, text, day in items:
        data = RecurringCreate(amount=amount, category=category, description=text,
                               spent_on=first_of_next.replace(day=day))
        recurring_service.create_recurring(db, user_id, data)


def add_subscription_history(db: Session, user_id: int, today: date) -> None:
    """Payments that came every month (but are not recurring yet), for the subscription
    finder to discover: 4 months of Ooredoo Fiber and Spotify, the last one 10 days ago."""
    last = today - timedelta(days=10)
    for amount, category, text in ((230, Category.BILLS, "Ooredoo Fiber"),
                                   (19.99, Category.OTHER, "Spotify Premium")):
        for n in range(3, -1, -1):
            year, month = last.year, last.month - n
            while month < 1:
                year, month = year - 1, month + 12
            when = recurring_service.due_date(year, month, last.day)
            data = ExpenseCreate(amount=amount, category=category,
                                 description=f"{text} {when:%b}", spent_on=when)
            expense_service.create_expense(db, user_id, data)


def add_loans(db: Session, user_id: int) -> None:
    """Two loans for the debt planner."""
    loan_service.save(db, user_id, LoanIn(name="Car loan", balance=38000, annual_rate=6.5,
                                          monthly_payment=1150))
    loan_service.save(db, user_id, LoanIn(name="Credit card", balance=6500, annual_rate=24,
                                          monthly_payment=350))


def add_categories(db: Session, user_id: int) -> None:
    """One custom category, used by the Netflix recurring expense."""
    category_service.create(db, user_id, CategoryIn(name="Subscriptions", color="#8e44ad",
                                                    icon="📺"))
    db.execute(update(RecurringExpense)
               .where(RecurringExpense.user_id == user_id,
                      RecurringExpense.description == "Netflix subscription")
               .values(category="Subscriptions"))
    db.commit()


def add_goals(db: Session, user_id: int, today: date) -> None:
    """A goal with a date (about six months away) and one without."""
    in_six_months = date(today.year + (today.month + 5) // 12, (today.month + 5) % 12 + 1, 1)
    trip = goal_service.create_goal(
        db, user_id, GoalCreate(name="Trip to India", target_amount=5000,
                                target_date=in_six_months, starting_amount=800), today)
    goal_service.add_contribution(db, trip, ContributionIn(amount=400, made_on=today))
    goal_service.create_goal(
        db, user_id, GoalCreate(name="Emergency fund", target_amount=10000,
                                starting_amount=3000), today)


def add_accounts(db: Session, user_id: int, today: date) -> None:
    """Three wallets. The demo's existing expenses and income move into them."""
    cash = account_service.create_account(
        db, user_id, AccountIn(name="Cash wallet", kind=AccountKind.CASH, opening_balance=200))
    bank = account_service.create_account(
        db, user_id, AccountIn(name="QNB current", kind=AccountKind.BANK, opening_balance=6000))
    card = account_service.create_account(
        db, user_id, AccountIn(name="Visa card", kind=AccountKind.CARD, opening_balance=0))
    for income in db.scalars(select(Income).where(Income.user_id == user_id)):
        income.account_id = bank.id
    for expense in db.scalars(select(Expense).where(Expense.user_id == user_id)):
        if expense.category == Category.SHOPPING:
            expense.account_id = card.id
        elif expense.category in (Category.FOOD, Category.TRANSPORT):
            expense.account_id = cash.id
        else:
            expense.account_id = bank.id
    db.commit()
    account_service.create_transfer(db, user_id, TransferIn(
        from_account_id=bank.id, to_account_id=cash.id, amount=500, made_on=today,
        note="ATM withdrawal"))


def add_household(db: Session, user_id: int, today: date) -> None:
    """'Demo home' shared with a second demo user (same password), with a few shared costs."""
    partner = user_service.get_user_by_email(db, PARTNER_EMAIL)
    if partner is None:
        partner = user_service.create_user(db, UserCreate(email=PARTNER_EMAIL,
                                                          password=DEMO_PASSWORD))
    if household_service.membership(db, partner.id) is not None:
        return
    household_service.create(db, user_id, "Demo home")
    member = household_service.membership(db, user_id)
    assert member is not None
    db.add(household_service.HouseholdMember(household_id=member.household_id,
                                             user_id=partner.id, role="member"))
    db.commit()
    first = today.replace(day=1)
    costs = [(3000, Category.BILLS, "Rent", user_id, 1), (420, Category.FOOD, "Groceries",
             partner.id, min(3, today.day)), (180, Category.BILLS, "Internet", user_id,
                                               min(5, today.day))]
    for amount, category, text, payer, day in costs:
        household_service.add_expense(db, user_id, SharedExpenseIn(
            amount=amount, category=category, description=text, paid_by_id=payer,
            spent_on=first.replace(day=day)))
    household_service.settle(db, partner.id, SettlementIn(to_user_id=user_id, amount=1000,
                                                          made_on=today))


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

        has_recurring = db.scalar(
            select(RecurringExpense.id).where(RecurringExpense.user_id == user.id))
        if has_recurring is None:
            add_recurring(db, user.id, today)
            print("Added demo recurring expenses (Netflix, gym).")

        has_history = db.scalar(select(Expense.id).where(
            Expense.user_id == user.id, Expense.description.like("Ooredoo Fiber%")))
        if has_history is None:
            add_subscription_history(db, user.id, today)
            print("Added 4 months of Ooredoo Fiber and Spotify (for the subscription finder).")

        if not loan_service.list_loans(db, user.id):
            add_loans(db, user.id)
            print("Added 2 demo loans (car loan, credit card).")

        if not category_service.custom_categories(db, user.id):
            add_categories(db, user.id)
            print("Added a demo custom category (Subscriptions).")

        if db.scalar(select(SavingsGoal.id).where(SavingsGoal.user_id == user.id)) is None:
            add_goals(db, user.id, today)
            print("Added demo savings goals (Trip to India, Emergency fund).")

        if db.scalar(select(Account.id).where(Account.user_id == user.id)) is None:
            add_accounts(db, user.id, today)
            print("Added demo accounts (Cash wallet, QNB current, Visa card) and a transfer.")

        if household_service.membership(db, user.id) is None:
            add_household(db, user.id, today)
            print(f"Added 'Demo home' shared with {PARTNER_EMAIL} / {DEMO_PASSWORD}.")


if __name__ == "__main__":
    seed()
