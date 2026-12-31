"""Create the demo users with a year of invented data.

Run the migrations first:  alembic upgrade head
Then:                      python -m app.seed
Log in with:               demo@example.com / demo12345

Running it again starts over: both demo users are deleted and created again. Other users are
never touched. The server does the same once a day (see refresh_demo), so visitors always find
data up to today, and nothing another visitor typed.
"""
import logging
import random
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import (
    AccountKind,
    Category,
    Expense,
    Income,
    IncomeSource,
    RecurringExpense,
    Transfer,
    User,
)
from app.schemas import (
    AccountIn,
    BudgetIn,
    CategoryIn,
    ContributionIn,
    GoalCreate,
    LoanIn,
    RecurringCreate,
    SettlementIn,
    SharedExpenseIn,
    UserCreate,
)
from app.services import (
    account_service,
    budget_service,
    category_budget_service,
    category_service,
    goal_service,
    household_service,
    loan_service,
    recurring_service,
    sms_service,
    tag_service,
    user_service,
)
from app.services.session_service import as_utc

DEMO_EMAIL = "demo@example.com"
DEMO_PASSWORD = "demo12345"
PARTNER_EMAIL = "partner@example.com"   # a second demo login, to show the shared household

logger = logging.getLogger("app")

# One month of spending: (from day, to day, category, description, lowest, highest, paid with).
# The exact day and amount change every month, but are the same each time the demo is made.
MONTH = [
    (1, 3, Category.FOOD, "Lulu Hypermarket", 90, 170, "bank"),
    (2, 6, Category.TRANSPORT, "Fuel, Woqod", 45, 80, "bank"),
    (4, 8, Category.BILLS, "Kahramaa electricity and water", 140, 420, "bank"),
    (5, 9, Category.FOOD, "Lunch with colleagues", 25, 60, "cash"),
    (7, 11, Category.FOOD, "Al Meera groceries", 50, 120, "bank"),
    (9, 13, Category.SHOPPING, "Clothes, Villaggio", 80, 260, "card"),
    (11, 14, Category.FOOD, "Dinner with friends", 45, 110, "card"),
    (12, 16, Category.HEALTH, "Pharmacy", 20, 95, "bank"),
    (13, 17, Category.TRANSPORT, "Karwa taxi", 15, 40, "cash"),
    (15, 19, Category.FOOD, "Lulu Hypermarket", 80, 160, "bank"),
    (18, 22, Category.TRANSPORT, "Fuel, Woqod", 45, 80, "bank"),
    (20, 24, Category.SHOPPING, "Home and kitchen", 40, 180, "card"),
    (23, 27, Category.FOOD, "Al Meera groceries", 50, 120, "bank"),
    (25, 28, Category.FOOD, "Karak and snacks", 8, 25, "cash"),
]
# Once in the year: (months ago, day, category, description, amount, tags)
ONCE = [
    (2, 9, Category.TRANSPORT, "Flight to Kochi", 1150, ["trip-india"]),
    (2, 19, Category.SHOPPING, "Gifts for the family", 420, ["trip-india", "family"]),
    (5, 12, Category.HEALTH, "Dentist", 350, []),
    (8, 16, Category.SHOPPING, "Laptop repair", 480, ["work"]),
]
TAGS = {"Dinner with friends": ["friends"], "Lunch with colleagues": ["work"]}
BANK_SMS = [
    "Debit Card **0286 was used for QAR 38.50 at TALABAT on {day}. Available balance QAR 9,812.40",
    "Debit Card **0286 was used for QAR 64.00 at WOQOD on {day}. Available balance QAR 9,748.40",
    "Dear customer, cash withdrawal of QAR 300.00 from ATM with card **0286 on {day}.",
]


def month_start(today: date, months_ago: int) -> date:
    year, month = divmod(today.year * 12 + today.month - 1 - months_ago, 12)
    return date(year, month + 1, 1)


def add_spending(db: Session, user_id: int, today: date, accounts: dict[str, int]) -> None:
    """Twelve months, this one only up to today. Saved in one go, so it is quick on a remote
    database too."""
    for ago in range(11, -1, -1):
        start = month_start(today, ago)
        rng = random.Random(start.toordinal())
        rows = [(start.replace(day=rng.randint(first, last)), category, text,
                 round(rng.uniform(low, high) * 4) / 4, TAGS.get(text, []), wallet)
                for first, last, category, text, low, high, wallet in MONTH]
        rows += [(start.replace(day=day), category, text, amount, tags, "card")
                 for months, day, category, text, amount, tags in ONCE if months == ago]
        for when, category, text, amount, tags, wallet in rows:
            if when <= today:
                expense = Expense(user_id=user_id, amount=amount, category=category,
                                  description=text, spent_on=when, account_id=accounts[wallet])
                db.add(expense)
                if tags:
                    expense.tag_list = tag_service.get_or_create(db, user_id, tags)
                    db.flush()
        db.add(Income(user_id=user_id, amount=4500, source=IncomeSource.SALARY,
                      description="Monthly salary", received_on=start,
                      account_id=accounts["bank"]))
        if ago % 4 == 1:
            db.add(Income(user_id=user_id, amount=600, source=IncomeSource.FREELANCE,
                          description="Website project", received_on=start.replace(day=20),
                          account_id=accounts["bank"]))
        moves = [(2, "cash", 120, "ATM withdrawal"), (3, "savings", 1200, "Monthly saving"),
                 (5, "card", 400, "Card bill")]
        for day, target, amount, note in moves:
            if start.replace(day=day) <= today:
                db.add(Transfer(user_id=user_id, from_account_id=accounts["bank"],
                                to_account_id=accounts[target], amount=amount,
                                made_on=start.replace(day=day), note=note))
    db.commit()


def add_category_budgets(db: Session, user_id: int, today: date) -> None:
    """Shopping carries its unspent money over, since last month."""
    limits = [(Category.FOOD, 800), (Category.BILLS, 700), (Category.SHOPPING, 450),
              (Category.TRANSPORT, 250)]
    for category, amount in limits:
        limit = category_budget_service.set_category_budget(
            db, user_id, category, BudgetIn(monthly_amount=amount))
        if category is Category.SHOPPING:
            limit.carry_from = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    db.commit()


def add_recurring(db: Session, user_id: int, today: date) -> None:
    """Two monthly items that start next month, so they do not change this month's numbers."""
    first_of_next = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
    items = [(45, Category.OTHER, "Netflix subscription", 5),
             (250, Category.HEALTH, "Gym membership", 10)]
    for amount, category, text, day in items:
        data = RecurringCreate(amount=amount, category=category, description=text,
                               spent_on=first_of_next.replace(day=day))
        recurring_service.create_recurring(db, user_id, data)


def add_subscription_history(db: Session, user_id: int, today: date, account_id: int) -> None:
    """Payments that came every month (but are not recurring yet), for the subscription
    finder to discover. The last one was 10 days ago."""
    last = today - timedelta(days=10)
    for amount, category, text in ((230, Category.BILLS, "Ooredoo Fiber"),
                                   (19.99, Category.OTHER, "Spotify Premium")):
        for ago in range(10, -1, -1):
            start = month_start(last, ago)
            when = recurring_service.due_date(start.year, start.month, last.day)
            db.add(Expense(user_id=user_id, amount=amount, category=category, spent_on=when,
                           description=f"{text} {when:%b}", account_id=account_id))
    db.commit()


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


def add_accounts(db: Session, user_id: int) -> dict[str, int]:
    """Four wallets: {"cash": id, ...}"""
    wallets = [("cash", "Cash wallet", AccountKind.CASH, 150),
               ("bank", "QNB current", AccountKind.BANK, 3200),
               ("card", "Visa card", AccountKind.CARD, 0),
               ("savings", "Savings", AccountKind.SAVINGS, 2000)]
    return {key: account_service.create_account(
        db, user_id, AccountIn(name=name, kind=kind, opening_balance=opening)).id
        for key, name, kind, opening in wallets}


def add_bank_sms(db: Session, user: User, today: date) -> None:
    """Three bank SMS, read by the real parser: two payments, and one waiting for a check."""
    for days_ago, text in enumerate(BANK_SMS):
        day = today - timedelta(days=days_ago)
        sms_service.receive(db, user, text.format(day=f"{day:%d/%m/%Y}"), "QNB",
                            datetime.combine(day, time(12), UTC))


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


def seed(db: Session, today: date) -> None:
    """Delete both demo users and make them again."""
    for email in (DEMO_EMAIL, PARTNER_EMAIL):
        old = user_service.get_user_by_email(db, email)
        if old is not None:
            user_service.delete_account(db, old)
    user = user_service.create_user(db, UserCreate(email=DEMO_EMAIL, password=DEMO_PASSWORD))
    accounts = add_accounts(db, user.id)
    add_spending(db, user.id, today, accounts)
    add_subscription_history(db, user.id, today, accounts["bank"])
    add_bank_sms(db, user, today)
    budget_service.set_budget(db, user.id, BudgetIn(monthly_amount=2500))
    add_category_budgets(db, user.id, today)
    add_recurring(db, user.id, today)
    add_categories(db, user.id)
    add_loans(db, user.id)
    add_goals(db, user.id, today)
    add_household(db, user.id, today)


def refresh_demo(db: Session, today: date) -> bool:
    """Called when the server starts. Renews the demo if it was made before today. Does
    nothing where nobody ran this script, so a private copy of the app has no demo users."""
    user = user_service.get_user_by_email(db, DEMO_EMAIL)
    if user is None or as_utc(user.created_at).date() >= today:
        return False
    seed(db, today)
    logger.info("The demo data was renewed")
    return True


if __name__ == "__main__":
    with SessionLocal() as session:
        seed(session, date.today())
    print(f"The demo is ready: {DEMO_EMAIL} / {DEMO_PASSWORD}, shared with {PARTNER_EMAIL}")
