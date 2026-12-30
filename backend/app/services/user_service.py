"""Business logic for user accounts."""
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    Account,
    BackupCode,
    Budget,
    CategoryBudget,
    CustomCategory,
    DismissedSuggestion,
    Expense,
    GoalContribution,
    HouseholdInvite,
    Income,
    Loan,
    LoginAttempt,
    MerchantRule,
    PasswordResetToken,
    Receipt,
    RecurringExpense,
    RefreshToken,
    SavingsGoal,
    SmsLink,
    SmsMessage,
    Transfer,
    User,
)
from app.schemas import UserCreate
from app.security import NOBODY, hash_password, verify_password
from app.services import household_service, tag_service


def get_user_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def create_user(db: Session, data: UserCreate) -> User:
    user = User(email=data.email, hashed_password=hash_password(data.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    """Return the user if the email and password are right, otherwise None."""
    user = get_user_by_email(db, email)
    right = verify_password(password, user.hashed_password if user else NOBODY)
    return user if right else None


def update_settings(db: Session, user: User, currency: str | None,
                    bill_reminders: bool | None) -> User:
    if currency is not None:
        user.currency = currency
    if bill_reminders is not None:
        user.bill_reminders = bill_reminders
    db.commit()
    db.refresh(user)
    return user


def change_password(db: Session, user: User, current: str, new: str) -> bool:
    """False (and nothing changes) when the current password is wrong."""
    if not verify_password(current, user.hashed_password):
        return False
    user.hashed_password = hash_password(new)
    db.commit()
    return True


# Every table that holds a user's data. Deleted explicitly (not only by ON DELETE CASCADE),
# so it also works on SQLite, where foreign keys are not enforced by default.
# Contributions come before goals because they point to a goal.
USER_TABLES = (SmsMessage, SmsLink, MerchantRule,   # SMS rows point to expenses: first
               Receipt, Expense, Income, Budget, CategoryBudget, RecurringExpense, RefreshToken,
               GoalContribution, SavingsGoal, PasswordResetToken, Transfer, Account,
               BackupCode, CustomCategory, DismissedSuggestion, Loan)


def delete_account(db: Session, user: User) -> None:
    """Delete the user and ALL their data, in one transaction (all or nothing)."""
    household_service.forget_user(db, user.id)      # shared history stays, as "former member"
    tag_service.delete_all_for_user(db, user.id)    # tag links first: they point to expenses
    for table in USER_TABLES:
        db.execute(delete(table).where(table.user_id == user.id))
    # rows that know the person by email address, not by user id
    db.execute(delete(HouseholdInvite).where(HouseholdInvite.email == user.email))
    db.execute(delete(LoginAttempt).where(LoginAttempt.email == user.email))
    db.delete(user)
    db.commit()
