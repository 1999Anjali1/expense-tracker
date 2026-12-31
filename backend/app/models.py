"""Database tables (SQLAlchemy ORM models)."""
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Table,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class AccountKind(StrEnum):
    CASH = "Cash"
    BANK = "Bank"
    CARD = "Credit card"
    SAVINGS = "Savings"


class Category(StrEnum):
    FOOD = "Food"
    TRANSPORT = "Transport"
    BILLS = "Bills"
    SHOPPING = "Shopping"
    HEALTH = "Health"
    OTHER = "Other"


# The look of the built-in categories (colour for charts, emoji icon). Custom categories
# store their own colour and icon in the "categories" table.
BUILTIN_STYLE: dict[str, tuple[str, str]] = {
    "Food": ("#2e86de", "🍔"),
    "Transport": ("#10ac84", "🚗"),
    "Bills": ("#6c5ce7", "🧾"),
    "Shopping": ("#ee5253", "🛍️"),
    "Health": ("#ff9f43", "💊"),
    "Other": ("#8395a7", "📦"),
}


class IncomeSource(StrEnum):
    SALARY = "Salary"
    FREELANCE = "Freelance"
    BUSINESS = "Business"
    INVESTMENT = "Investment"
    GIFT = "Gift"
    OTHER = "Other"


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255))   # never the real password
    currency: Mapped[str] = mapped_column(String(3), default="QAR", server_default="QAR")
    # Goes up on "log out everywhere" and password change: older access tokens stop working.
    token_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    # Email me a few days before a recurring expense is due (off until the user turns it on)
    bill_reminders: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Two-factor login (authenticator app). The secret is stored ENCRYPTED.
    totp_secret: Mapped[str | None] = mapped_column(String(255), nullable=True)
    totp_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    totp_last_step: Mapped[int | None] = mapped_column(Integer, nullable=True)  # no code reuse
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# Which tags are on which expense (many-to-many: an expense can have several tags,
# and a tag is on many expenses).
expense_tags = Table(
    "expense_tags",
    Base.metadata,
    Column("expense_id", ForeignKey("expenses.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True),
)


class Tag(Base):
    """A free label like "trip-india" or "work", across categories. Lower case, unique per
    user. A tag only exists while at least one expense uses it."""
    __tablename__ = "tags"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_tags_user_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(20))


class Receipt(Base):
    """The photo (or PDF) of the receipt for one expense.

    Kept in the database: Render's free disk is wiped on every deploy, and the database is
    backed up. Photos are shrunk to at most 1600 px (about 100-300 KB) and every user has a
    storage limit, so this stays small.
    """
    __tablename__ = "receipts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    expense_id: Mapped[int] = mapped_column(
        ForeignKey("expenses.id", ondelete="CASCADE"), unique=True)   # one per expense
    content_type: Mapped[str] = mapped_column(String(40))     # image/jpeg or application/pdf
    size: Mapped[int] = mapped_column(Integer)                # bytes
    original_name: Mapped[str] = mapped_column(String(100), default="")
    # deferred: the bytes are only read when the file itself is asked for,
    # not every time an expense is loaded
    data: Mapped[bytes] = mapped_column(LargeBinary, deferred=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ExchangeRate(Base):
    """A day's exchange rate, saved once so the same day is never downloaded again."""
    __tablename__ = "exchange_rates"
    __table_args__ = (UniqueConstraint("base", "quote", "day", name="uq_exchange_rates_pair_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    base: Mapped[str] = mapped_column(String(3))      # 1 base = rate quote (1 INR = 0.0437 QAR)
    quote: Mapped[str] = mapped_column(String(3))
    day: Mapped[date] = mapped_column(Date)
    rate: Mapped[float] = mapped_column(Numeric(18, 8, asdecimal=False))


class Expense(Base):
    __tablename__ = "expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    category: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(100))
    spent_on: Mapped[date] = mapped_column(Date, index=True)
    # Which wallet / bank account it was paid from (optional). Deleting the account keeps it.
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Paid in another currency (e.g. INR 1,000 on a trip): the original amount and the rate.
    # `amount` above is always in the user's own currency, so every report keeps working.
    original_amount: Mapped[float | None] = mapped_column(Numeric(18, 2, asdecimal=False),
                                                          nullable=True)
    original_currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    exchange_rate: Mapped[float | None] = mapped_column(Numeric(18, 8, asdecimal=False),
                                                        nullable=True)
    # Parts of ONE receipt split across categories share this id (None = a normal expense).
    # Each part is a normal expense, so totals, budgets and reports need no changes.
    split_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    # Where it came from: None = typed in the app, "sms" = read from a bank SMS
    source: Mapped[str | None] = mapped_column(String(10), nullable=True)
    # selectin: the tags of a whole page of expenses are loaded in ONE extra query
    tag_list: Mapped[list[Tag]] = relationship(secondary=expense_tags, lazy="selectin")

    # The receipt photo, if any (without its bytes). Deleting the expense deletes it too.
    receipt: Mapped[Receipt | None] = relationship(lazy="selectin", cascade="all, delete-orphan")

    @property
    def has_receipt(self) -> bool:
        return self.receipt is not None

    @property
    def tags(self) -> list[str]:
        """The tag names, A-Z (what the API returns)."""
        return sorted(tag.name for tag in self.tag_list)


class CustomCategory(Base):
    """A category the user made (e.g. "Kids school"). Expenses keep the category NAME,
    like the built-in ones, so renaming a category also renames it on the user's expenses."""
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("user_id", "name", name="uq_categories_user_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(20))
    color: Mapped[str] = mapped_column(String(7))         # "#a1b2c3"
    icon: Mapped[str] = mapped_column(String(16))         # an emoji
    hidden: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Budget(Base):
    """Each user has at most one monthly budget."""
    __tablename__ = "budgets"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), unique=True
    )
    monthly_amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    # Unspent money goes to the next month, starting with this month ("2026-12"); None = off.
    # carry_base: what was carried into that first month (see budget_service).
    carry_from: Mapped[str | None] = mapped_column(String(7))
    carry_base: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False), default=0,
                                              server_default="0")


class Income(Base):
    """Money coming in (salary, freelance work, ...). Belongs to one user."""
    __tablename__ = "incomes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    source: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(100), default="")
    received_on: Mapped[date] = mapped_column(Date, index=True)
    # Which wallet / bank account it was received into (optional). Deleting the account keeps it.
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CategoryBudget(Base):
    """A monthly limit for one category (e.g. Food: 800). One per user and category."""
    __tablename__ = "category_budgets"
    __table_args__ = (
        UniqueConstraint("user_id", "category", name="uq_category_budgets_user_category"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    category: Mapped[str] = mapped_column(String(20))
    monthly_amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    # Unspent money goes to the next month: the same two columns as in Budget
    carry_from: Mapped[str | None] = mapped_column(String(7))
    carry_base: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False), default=0,
                                              server_default="0")


class Loan(Base):
    """A loan or debt the user is paying off (car loan, credit card, personal loan)."""
    __tablename__ = "loans"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    balance: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))       # still owed
    annual_rate: Mapped[float] = mapped_column(Numeric(6, 3, asdecimal=False))   # % a year
    monthly_payment: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DismissedSuggestion(Base):
    """A repeating payment the user said is "not a subscription": don't suggest it again."""
    __tablename__ = "dismissed_suggestions"
    __table_args__ = (UniqueConstraint("user_id", "key", name="uq_dismissed_suggestions_user_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    key: Mapped[str] = mapped_column(String(16))   # see subscription_service.key_of


class RecurringExpense(Base):
    """An expense that repeats every month (rent, a subscription...).

    `next_due` is the date of the next expense to create. The background job creates every
    expense whose date has arrived and moves `next_due` one month on, so nothing is added twice.
    """
    __tablename__ = "recurring_expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    category: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(100))
    day_of_month: Mapped[int] = mapped_column(SmallInteger)   # 1-31 (short month: last day)
    next_due: Mapped[date] = mapped_column(Date, index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    # The due date we already sent a reminder for, so each bill is reminded only once
    reminded_for: Mapped[date | None] = mapped_column(Date, nullable=True)
    # Which wallet / bank account it was paid from (optional). Deleting the account keeps it.
    account_id: Mapped[int | None] = mapped_column(
        ForeignKey("accounts.id", ondelete="SET NULL"), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RefreshToken(Base):
    """One row per refresh token. Only a SHA-256 hash is stored, never the token itself.

    Every refresh replaces the token with a new one (rotation). The old row is kept as
    "revoked" so that if a stolen old token is used again, we notice and end all sessions.
    """
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    user_agent: Mapped[str] = mapped_column(String(200), default="")
    session_started: Mapped[datetime] = mapped_column(DateTime(timezone=True))  # first login
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))       # this token
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    replaced_by_id: Mapped[int | None] = mapped_column(Integer, nullable=True)


class SavingsGoal(Base):
    """Something to save for, e.g. "Trip to India: 5,000 by June". The date is optional."""
    __tablename__ = "savings_goals"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(60))
    target_amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    target_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class GoalContribution(Base):
    """Money put into a goal (positive) or taken out of it (negative).

    The saved amount is the SUM of these rows, so there is always a history.
    """
    __tablename__ = "goal_contributions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    goal_id: Mapped[int] = mapped_column(ForeignKey("savings_goals.id", ondelete="CASCADE"),
                                         index=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    made_on: Mapped[date] = mapped_column(Date)


class PasswordResetToken(Base):
    """A one-time "forgot password" link. Only a hash is stored; it expires quickly."""
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Account(Base):
    """A wallet: cash, a bank account, a credit card or savings.

    The balance is not stored. It is worked out from the opening balance plus the money
    in, minus the money out, plus/minus transfers, so it can never get out of step.
    """
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(40))
    kind: Mapped[str] = mapped_column(String(20))
    opening_balance: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False), default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Transfer(Base):
    """Money moved between two of the user's accounts (e.g. ATM: Bank -> Cash).
    It is not spending, so it does not appear in budgets or reports."""
    __tablename__ = "transfers"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    from_account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    to_account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    made_on: Mapped[date] = mapped_column(Date, index=True)
    note: Mapped[str] = mapped_column(String(100), default="")


# ---------- Shared household ----------
class Household(Base):
    """A shared space (a couple, flatmates) for costs that are split between people.
    Each person's own expenses, income and accounts stay private."""
    __tablename__ = "households"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class HouseholdMember(Base):
    __tablename__ = "household_members"
    __table_args__ = (UniqueConstraint("user_id", name="uq_household_members_user_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(
        ForeignKey("households.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(String(10))           # "owner" or "member"
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class HouseholdInvite(Base):
    """A one-time invite link for ONE email address. Only a hash of the token is stored."""
    __tablename__ = "household_invites"

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(
        ForeignKey("households.id", ondelete="CASCADE"), index=True)
    email: Mapped[str] = mapped_column(String(255))
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    invited_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SharedExpense(Base):
    """A cost paid by one member and split between some members (see SharedExpenseShare)."""
    __tablename__ = "shared_expenses"

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(
        ForeignKey("households.id", ondelete="CASCADE"), index=True)
    # SET NULL: if someone deletes their account, the history stays ("former member")
    paid_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    category: Mapped[str] = mapped_column(String(20))
    description: Mapped[str] = mapped_column(String(100))
    spent_on: Mapped[date] = mapped_column(Date, index=True)


class SharedExpenseShare(Base):
    """How much of a shared expense one member owes. The shares add up to the amount."""
    __tablename__ = "shared_expense_shares"

    id: Mapped[int] = mapped_column(primary_key=True)
    expense_id: Mapped[int] = mapped_column(
        ForeignKey("shared_expenses.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))


class Settlement(Base):
    """A payment between two members to settle up ("Sudheesh paid Anjali 150")."""
    __tablename__ = "settlements"

    id: Mapped[int] = mapped_column(primary_key=True)
    household_id: Mapped[int] = mapped_column(
        ForeignKey("households.id", ondelete="CASCADE"), index=True)
    from_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    to_user_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    amount: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    made_on: Mapped[date] = mapped_column(Date)


class LoginAttempt(Base):
    """One FAILED login. Used to slow down password guessing; old rows are cleaned up."""
    __tablename__ = "login_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), index=True)
    ip: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)


class BackupCode(Base):
    """A one-time code for logging in when the phone is lost. Only a keyed hash is stored."""
    __tablename__ = "backup_codes"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    code_hash: Mapped[str] = mapped_column(String(64))
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SmsLink(Base):
    """The personal key a phone uses to send bank SMS to the app (one per user).
    Only a hash is stored: the key itself is shown once, when it is made."""
    __tablename__ = "sms_links"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class SmsMessage(Base):
    """A bank SMS the app received, what was read from it, and what was done with it."""
    __tablename__ = "sms_messages"
    __table_args__ = (
        UniqueConstraint("user_id", "fingerprint", name="uq_sms_messages_user_fingerprint"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    sender: Mapped[str | None] = mapped_column(String(40), nullable=True)
    text: Mapped[str] = mapped_column(String(1000))            # card numbers and balance hidden
    # payment, refund, withdrawal, ignored or unclear
    kind: Mapped[str] = mapped_column(String(12))
    status: Mapped[str] = mapped_column(String(10), index=True)  # added, check, ignored, removed
    reason: Mapped[str] = mapped_column(String(120), default="")
    amount: Mapped[float | None] = mapped_column(Numeric(18, 2, asdecimal=False), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    merchant: Mapped[str | None] = mapped_column(String(100), nullable=True)
    card_last4: Mapped[str | None] = mapped_column(String(4), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)  # bank's local time
    fingerprint: Mapped[str] = mapped_column(String(64))        # the same payment is added once
    expense_id: Mapped[int | None] = mapped_column(
        ForeignKey("expenses.id", ondelete="SET NULL"), nullable=True)
    income_id: Mapped[int | None] = mapped_column(
        ForeignKey("incomes.id", ondelete="SET NULL"), nullable=True)


class MerchantRule(Base):
    """'Talabat is Food': learned when the user changes the category of an SMS expense."""
    __tablename__ = "merchant_rules"
    __table_args__ = (
        UniqueConstraint("user_id", "merchant_key", name="uq_merchant_rules_user_merchant"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    merchant_key: Mapped[str] = mapped_column(String(100))
    category: Mapped[str] = mapped_column(String(20))
