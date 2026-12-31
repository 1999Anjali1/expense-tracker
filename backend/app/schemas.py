"""API data shapes (Pydantic schemas): what the API accepts and returns."""
import re
from datetime import date, datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)

from app.models import AccountKind, Category, IncomeSource
from app.services.world_money import ALL_CURRENCIES
from app.services.world_money import KNOWN as KNOWN_CURRENCIES


def _known_currency(code: str) -> str:
    if code not in KNOWN_CURRENCIES:
        raise ValueError(f"Unknown currency: {code}")
    return code


# The currencies the app knows (every ISO 4217 currency in use): the user's own currency
# (every amount is stored in it), and the currency of an expense paid abroad (converted on
# the day it was paid).
Currency = Annotated[str, BeforeValidator(lambda v: v.strip().upper() if isinstance(v, str) else v),
                     AfterValidator(_known_currency)]
CURRENCIES: tuple[str, ...] = ALL_CURRENCIES

# The biggest amount: large enough for currencies with big numbers (IDR, VND, IRR)
MAX_MONEY = 1_000_000_000_000


# A category name: a built-in one ("Food") or one the user made ("Kids school").
# The routers check that it really exists for this user.
CategoryName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1,
                                                max_length=20)]


# ---------- Categories (built-in + your own) ----------
class CategoryIn(BaseModel):
    name: CategoryName
    color: str = Field(default="#64748b", pattern=r"^#[0-9a-fA-F]{6}$")
    icon: str = Field(default="🏷️", min_length=1, max_length=16)

    @field_validator("name")
    @classmethod
    def name_has_no_url_characters(cls, value: str) -> str:
        if any(char in value for char in '/\\?#%'):
            raise ValueError("A category name cannot contain / \\ ? # or %")
        return value

    @field_validator("icon")
    @classmethod
    def icon_is_short(cls, value: str) -> str:
        value = value.strip()
        if not value or len(value) > 8 or any(char.isalnum() for char in value):
            raise ValueError("Use one emoji as the icon")
        return value


class CategoryUpdate(CategoryIn):
    hidden: bool = False   # hidden = not offered when adding expenses; history stays


class CategoryRead(BaseModel):
    id: int | None          # None for the built-in categories (they cannot be changed)
    name: str
    color: str
    icon: str
    builtin: bool
    hidden: bool
    expense_count: int      # how many of your expenses use it


class ExpenseBase(BaseModel):
    amount: float = Field(gt=0, le=MAX_MONEY)
    category: CategoryName
    description: str = Field(min_length=1, max_length=100)
    spent_on: date
    account_id: int | None = None   # the wallet it was paid from (optional)

    @field_validator("amount")
    @classmethod
    def round_amount(cls, value: float) -> float:
        return round(value, 2)

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Description cannot be empty")
        return value


TAG_PATTERN = re.compile(r"^[\w-]{1,20}$")


def clean_tag(value: str) -> str:
    """" #Trip India " -> "trip-india". Letters (any language), digits, - and _ only."""
    tag = "-".join(value.strip().lstrip("#").strip().lower().split())
    if not TAG_PATTERN.match(tag):
        raise ValueError("A tag is 1-20 letters, digits, - or _ (e.g. trip-india)")
    return tag


class TaggedExpense(ExpenseBase):
    tags: list[str] = Field(default_factory=list, max_length=10)
    # Paid in another currency: send the original amount and currency. The rate is looked up
    # for the day (or send your own, e.g. your bank's), and `amount` is worked out from them.
    original_currency: Currency | None = None
    original_amount: float | None = Field(default=None, gt=0, le=MAX_MONEY)
    exchange_rate: float | None = Field(default=None, gt=0, le=1_000_000_000)

    @model_validator(mode="after")
    def original_needs_both(self):
        if (self.original_currency is None) != (self.original_amount is None):
            raise ValueError("Send both original_currency and original_amount (or neither)")
        return self

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, values: list[str]) -> list[str]:
        """Normalise every tag and drop repeats, keeping the order they were typed in."""
        return list(dict.fromkeys(clean_tag(value) for value in values))


class ExpenseCreate(TaggedExpense):
    """Data needed to create an expense. The date is optional (default: today)."""
    spent_on: date = Field(default_factory=date.today)


class ExpenseUpdate(TaggedExpense):
    """Data needed to update an expense (PUT sends all fields, tags too)."""


class ExpenseRead(ExpenseBase):
    """What the API returns for an expense."""
    model_config = ConfigDict(from_attributes=True)   # allows building it from a database object

    id: int
    tags: list[str] = []
    split_id: str | None = None   # set when this expense is one part of a split receipt
    has_receipt: bool = False     # a receipt photo / PDF is attached
    original_amount: float | None = None      # e.g. 1000 (when paid in another currency)
    original_currency: str | None = None      # e.g. "INR"
    exchange_rate: float | None = None        # e.g. 0.0437 (1 INR = 0.0437 QAR)
    source: str | None = None                 # "sms" when it was read from a bank SMS


# ---------- Split one receipt across categories ----------
class RateRead(BaseModel):
    base: str
    quote: str
    day: date
    rate: float       # 1 base = rate quote


class SplitPart(BaseModel):
    category: CategoryName
    amount: float = Field(gt=0, le=MAX_MONEY)

    @field_validator("amount")
    @classmethod
    def round_amount(cls, value: float) -> float:
        return round(value, 2)


class SplitIn(BaseModel):
    """One receipt (e.g. Lulu 500) split into 2-10 parts with different categories.
    The receipt total is the sum of the parts."""
    description: str = Field(min_length=1, max_length=100)
    spent_on: date = Field(default_factory=date.today)
    account_id: int | None = None
    tags: list[str] = Field(default_factory=list, max_length=10)
    parts: list[SplitPart] = Field(min_length=2, max_length=10)

    @field_validator("tags")
    @classmethod
    def clean_tags(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(clean_tag(value) for value in values))

    @field_validator("parts")
    @classmethod
    def one_part_per_category(cls, parts: list[SplitPart]) -> list[SplitPart]:
        if len({part.category for part in parts}) != len(parts):
            raise ValueError("Use each category only once (put the amounts together)")
        return parts


class SplitRead(BaseModel):
    split_id: str
    description: str
    spent_on: date
    account_id: int | None
    tags: list[str]
    total: float
    parts: list[ExpenseRead]


# ---------- Receipt photos ----------
class ReceiptInfo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    content_type: str
    size: int
    original_name: str
    created_at: datetime


class ReceiptScan(BaseModel):
    """What was read from a receipt. Any field can be missing: the user checks and fixes
    them in the form before saving."""
    merchant: str | None
    total: float | None
    spent_on: date | None
    category: str            # suggested from the shop name (learned or keywords)
    text: str                # what was read, so the user can see it


class StorageUse(BaseModel):
    used: int       # bytes
    limit: int


# ---------- Tags ----------
class TagSummary(BaseModel):
    name: str
    count: int        # how many expenses have it
    total: float      # how much they add up to


class TagRename(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def clean(cls, value: str) -> str:
        return clean_tag(value)


# ---------- Budget ----------
class BudgetIn(BaseModel):
    monthly_amount: float = Field(gt=0, le=MAX_MONEY)
    # Add what is left at the end of a month to the next one; left out = stays as it is
    carry_over: bool | None = None
    # The user's current month (their clock can be hours ahead of the server's)
    month: str | None = Field(default=None, pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")


class BudgetOut(BaseModel):
    monthly_amount: float | None   # None = no budget set yet
    carry_over: bool = False


class BudgetLevel(StrEnum):
    OK = "OK"
    WARNING = "WARNING"           # 80% or more of the budget used
    OVER_BUDGET = "OVER_BUDGET"   # more than 100% used
    NO_BUDGET = "NO_BUDGET"


class BudgetStatus(BaseModel):
    budget: float | None
    spent: float
    remaining: float | None
    percent: float | None
    level: BudgetLevel
    # budget = monthly_amount + carried_over
    monthly_amount: float | None = None
    carried_over: float = 0        # unspent money from earlier months
    carry_over: bool = False       # is carrying over turned on?


# ---------- Budget per category ----------
class CategoryBudgetIn(BudgetIn):
    pass


class CategoryBudgetOut(BaseModel):
    category: CategoryName
    monthly_amount: float
    carry_over: bool = False


class CategoryBudgetStatus(BudgetStatus):
    """One row of the budgets page: the category, its limit and how much is used this month."""
    category: CategoryName


# ---------- Recurring expenses ----------
class RecurringCreate(ExpenseBase):
    """A monthly expense. `spent_on` is the date of the FIRST one; it repeats on that day."""
    spent_on: date = Field(default_factory=date.today)


class RecurringUpdate(RecurringCreate):
    """PUT sends all fields. Setting active=False pauses it; True resumes it (no back-filling)."""
    active: bool = True


class RecurringRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: float
    category: CategoryName
    description: str
    day_of_month: int
    next_due: date
    active: bool
    account_id: int | None


class SubscriptionSuggestion(BaseModel):
    """A payment that came back every month and is not a recurring expense yet."""
    key: str
    description: str
    category: str
    amount: float           # the usual amount
    amount_varies: bool     # e.g. an electricity bill
    day_of_month: int
    times: int              # how many payments were found
    first_date: date
    last_date: date
    next_due: date          # when the recurring expense would start
    yearly_cost: float


class LoanIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    balance: float = Field(gt=0, le=MAX_MONEY)              # still owed
    annual_rate: float = Field(ge=0, le=100)                   # % a year, e.g. 7.5
    monthly_payment: float = Field(gt=0, le=MAX_MONEY)


class LoanRead(LoanIn):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payoff_months: int | None      # with only the monthly payment (None = never)
    covers_interest: bool          # False: the payment is less than the monthly interest


class StrategyResult(BaseModel):
    strategy: Literal["minimum", "avalanche", "snowball"]
    months: int | None             # until debt-free (None = never with these payments)
    debt_free_on: date | None
    total_interest: float
    interest_saved: float          # compared with paying only the minimums
    months_saved: int | None
    order: list[str]               # loan names, in the order they are paid off
    balances: list[float]          # total owed at the end of each month (for the chart)


class LoanPlan(BaseModel):
    extra: float                   # extra money per month on top of the payments
    monthly_total: float           # all the monthly payments + extra
    total_owed: float
    strategies: list[StrategyResult]
    recommended: Literal["minimum", "avalanche", "snowball"]


class RecurringRun(BaseModel):
    created: int   # how many expenses were added


# ---------- Summary report ----------
class CategoryTotal(BaseModel):
    category: CategoryName
    total: float
    percent: float


class MonthTotal(BaseModel):
    month: str   # "2026-12"
    total: float


class Summary(BaseModel):
    month: str
    total: float                  # spent this month
    income: float                 # received this month
    savings: float                # income - spent (can be negative)
    savings_rate: float | None    # savings as % of income (None if there was no income)
    by_category: list[CategoryTotal]
    monthly_totals: list[MonthTotal]
    top_expenses: list[ExpenseRead]
    budget: BudgetStatus


# ---------- Users and login ----------
class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def lowercase_email(cls, value: str) -> str:
        return value.lower()


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    currency: Currency
    bill_reminders: bool
    totp_enabled: bool


class SettingsUpdate(BaseModel):
    """Send only what changes."""
    currency: Currency | None = None
    bill_reminders: bool | None = None


class ForgotPassword(BaseModel):
    email: EmailStr


class ResetPassword(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordChange(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class AccountDelete(BaseModel):
    password: str   # asked again, so a forgotten open laptop cannot delete the account


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = 0   # seconds until the access token expires


class TwoFactorChallenge(BaseModel):
    """Password was right, but the account has 2FA: send `challenge` + a code to
    /api/auth/login/2fa to finish logging in. The challenge is valid for 5 minutes."""
    two_factor_required: bool = True
    challenge: str


class TwoFactorLogin(BaseModel):
    challenge: str = Field(min_length=10, max_length=2000)
    code: str = Field(min_length=6, max_length=20)   # 6 digits, or a backup code


class TwoFactorSetup(BaseModel):
    secret: str          # to type in by hand if the QR code cannot be scanned
    otpauth_uri: str
    qr_png: str          # data:image/png;base64,... for an <img>


class TwoFactorCode(BaseModel):
    code: str = Field(min_length=6, max_length=20)


class TwoFactorDisable(TwoFactorCode):
    password: str


class BackupCodes(BaseModel):
    backup_codes: list[str]   # shown ONCE; only hashes are stored


class SessionRead(BaseModel):
    """One logged-in browser or device, for the Settings page."""
    id: int
    user_agent: str
    session_started: datetime   # when this browser logged in
    last_active: datetime       # when its token was last refreshed
    current: bool               # True for the browser making this request


# ---------- Search results (one page at a time) ----------
class ExpensePage(BaseModel):
    items: list[ExpenseRead]
    total: int        # how many expenses match, on all pages
    page: int
    page_size: int
    pages: int        # how many pages there are



# ---------- Income ----------
class IncomeBase(BaseModel):
    amount: float = Field(gt=0, le=MAX_MONEY)
    source: IncomeSource
    description: str = Field(default="", max_length=100)
    received_on: date
    account_id: int | None = None   # the account it went into (optional)

    @field_validator("amount")
    @classmethod
    def round_amount(cls, value: float) -> float:
        return round(value, 2)

    @field_validator("description")
    @classmethod
    def strip_description(cls, value: str) -> str:
        return value.strip()


class IncomeCreate(IncomeBase):
    """The date is optional (default: today)."""
    received_on: date = Field(default_factory=date.today)


class IncomeUpdate(IncomeBase):
    """PUT sends all fields."""


class IncomeRead(IncomeBase):
    model_config = ConfigDict(from_attributes=True)

    id: int


# ---------- Trend (chart): money in and out per month ----------
class TrendMonth(BaseModel):
    month: str
    total: float     # spent
    income: float    # received


# ---------- Reports page ----------
class YearMonth(BaseModel):
    month: str        # "2026-03"
    spent: float
    income: float
    savings: float    # income - spent


class YearReport(BaseModel):
    year: int
    months: list[YearMonth]            # always 12, January first (empty months are 0)
    total_spent: float
    total_income: float
    total_savings: float
    savings_rate: float | None         # % of the year's income saved; None without income
    by_category: list[CategoryTotal]   # the whole year, biggest first


class CategoryChange(BaseModel):
    category: CategoryName
    this_month: float
    last_month: float
    change: float                      # this_month - last_month
    change_percent: float | None       # None when last month was 0 (no base to compare with)


class CalendarDay(BaseModel):
    date: date
    spent: float
    expenses: int          # how many expenses
    income: float


class CalendarBill(BaseModel):
    """A recurring expense that will be added on this day (not paid yet)."""
    date: date
    recurring_id: int
    description: str
    category: str
    amount: float


class CalendarMonth(BaseModel):
    month: str
    days: list[CalendarDay]       # every day of the month, the 1st first
    bills: list[CalendarBill]     # still to come this month, by date
    total_spent: float
    total_income: float
    bills_total: float
    busiest_day: float            # the most spent on one day (for the colours)


class MonthComparison(BaseModel):
    month: str
    previous_month: str
    total_this_month: float
    total_last_month: float
    change: float
    change_percent: float | None
    categories: list[CategoryChange]   # every category, biggest change first


# ---------- Savings goals ----------
class GoalStatus(StrEnum):
    ON_TRACK = "ON_TRACK"        # still time left (or no date)
    ACHIEVED = "ACHIEVED"        # saved >= target
    OVERDUE = "OVERDUE"          # the date has passed and the goal is not reached


class GoalIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    target_amount: float = Field(gt=0, le=MAX_MONEY)
    target_date: date | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("The name cannot be empty")
        return value


class GoalCreate(GoalIn):
    starting_amount: float = Field(default=0, ge=0, le=MAX_MONEY)   # already saved


class GoalRead(BaseModel):
    id: int
    name: str
    target_amount: float
    target_date: date | None
    saved: float
    remaining: float
    percent: float
    months_left: int | None      # None without a date; 0 when the date has passed
    monthly_needed: float | None  # "save this much a month to reach it on time"
    status: GoalStatus


class ContributionIn(BaseModel):
    """Positive = add money, negative = take money out."""
    amount: float = Field(ge=-MAX_MONEY, le=MAX_MONEY)
    made_on: date = Field(default_factory=date.today)

    @field_validator("amount")
    @classmethod
    def not_zero(cls, value: float) -> float:
        if value == 0:
            raise ValueError("The amount cannot be 0")
        return round(value, 2)


class ContributionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: float
    made_on: date


# ---------- Bank statement import ----------
class AmountSign(StrEnum):
    NEGATIVE_IS_SPENDING = "negative"   # most banks: -45.00 is money going out
    POSITIVE_IS_SPENDING = "positive"   # some banks list spending as positive numbers


class ColumnMapping(BaseModel):
    """Which column holds what. Either `amount`, or `debit` (and maybe `credit`)."""
    date: str
    description: str
    amount: str | None = None
    debit: str | None = None
    credit: str | None = None
    date_format: str
    sign: AmountSign = AmountSign.NEGATIVE_IS_SPENDING


class CategorySource(StrEnum):
    LEARNED = "learned"   # from the user's own past expenses
    KEYWORD = "keyword"   # from the built-in list (e.g. "talabat" -> Food)
    DEFAULT = "default"   # no idea -> Other


class ImportRow(BaseModel):
    line: int                      # row number in the file (header = 1)
    spent_on: date
    description: str
    amount: float                  # always positive here: money spent
    category: CategoryName
    category_source: CategorySource
    duplicate: bool                # an expense with the same date, amount and text exists


class ImportPreview(BaseModel):
    columns: list[str]
    mapping: ColumnMapping
    rows: list[ImportRow]
    skipped_income: int            # money coming in (not an expense)
    errors: list[str]              # rows that could not be read, e.g. "Row 7: bad date"


class ImportItem(ExpenseBase):
    """One row the user chose to import (after checking it)."""


class ImportCommit(BaseModel):
    items: list[ImportItem] = Field(min_length=1, max_length=2000)


class ImportResult(BaseModel):
    created: int


# ---------- Accounts (wallets) and transfers ----------
class AccountIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    kind: AccountKind
    # Can be negative, e.g. a credit card that already has a bill to pay
    opening_balance: float = Field(default=0, ge=-MAX_MONEY, le=MAX_MONEY)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("The name cannot be empty")
        return value


class AccountRead(BaseModel):
    id: int
    name: str
    kind: AccountKind
    opening_balance: float
    money_in: float         # income + transfers in
    money_out: float        # expenses + transfers out
    balance: float          # opening + in - out (negative = you owe, e.g. a credit card)
    transactions: int       # how many expenses, incomes and transfers use it


class AccountsOverview(BaseModel):
    accounts: list[AccountRead]
    net_worth: float        # all balances added together


class TransferIn(BaseModel):
    from_account_id: int
    to_account_id: int
    amount: float = Field(gt=0, le=MAX_MONEY)
    made_on: date = Field(default_factory=date.today)
    note: str = Field(default="", max_length=100)

    @field_validator("amount")
    @classmethod
    def round_amount(cls, value: float) -> float:
        return round(value, 2)


class TransferRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_account_id: int
    to_account_id: int
    amount: float
    made_on: date
    note: str


# ---------- Shared household ----------
HouseholdRole = Literal["owner", "member"]


class HouseholdIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("The name cannot be empty")
        return value


class MemberRead(BaseModel):
    user_id: int
    email: str
    role: HouseholdRole
    balance: float          # + = the others owe them, - = they owe the others


class Debt(BaseModel):
    """One suggested payment to settle up."""
    from_user_id: int
    to_user_id: int
    amount: float


class InviteRead(BaseModel):
    id: int
    email: str
    expires_at: datetime


class InviteCreated(InviteRead):
    link: str               # the owner can copy it (e.g. to WhatsApp)
    emailed: bool = False   # False when email is not set up, and always in the demo


class HouseholdView(BaseModel):
    id: int
    name: str
    my_role: HouseholdRole
    members: list[MemberRead]
    debts: list[Debt]       # the fewest payments that settle everyone
    invites: list[InviteRead]   # pending invites (shown to the owner only)


class InviteIn(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def lowercase(cls, value: str) -> str:
        return value.lower()


class InvitePreview(BaseModel):
    household_name: str
    invited_email: str
    expires_at: datetime


class JoinIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


class SharedExpenseIn(BaseModel):
    """paid_by_id: who paid (default: you). split_between: who shares it (default: everyone).
    The split is equal; cents are spread so the shares add up exactly."""
    amount: float = Field(gt=0, le=MAX_MONEY)
    category: Category
    description: str = Field(min_length=1, max_length=100)
    spent_on: date = Field(default_factory=date.today)
    paid_by_id: int | None = None
    split_between: list[int] | None = Field(default=None, min_length=1, max_length=20)

    @field_validator("amount")
    @classmethod
    def round_amount(cls, value: float) -> float:
        return round(value, 2)

    @field_validator("description")
    @classmethod
    def description_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Description cannot be empty")
        return value


class ShareRead(BaseModel):
    user_id: int | None
    amount: float


class SharedExpenseRead(BaseModel):
    id: int
    amount: float
    category: Category
    description: str
    spent_on: date
    paid_by_id: int | None
    created_by_id: int | None
    shares: list[ShareRead]


class SettlementIn(BaseModel):
    to_user_id: int
    amount: float = Field(gt=0, le=MAX_MONEY)
    made_on: date = Field(default_factory=date.today)

    @field_validator("amount")
    @classmethod
    def round_amount(cls, value: float) -> float:
        return round(value, 2)


class SettlementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_user_id: int | None
    to_user_id: int | None
    amount: float
    made_on: date


# ---------- Full backup (export / restore as one JSON file) ----------
# Every list item is checked with the same rules as when it is typed in the app.
class BackupCategory(BaseModel):
    name: CategoryName
    color: str = Field(pattern=r"^#[0-9a-fA-F]{6}$")
    icon: str = Field(min_length=1, max_length=16)
    hidden: bool = False


class BackupAccount(AccountIn):
    id: int                       # the id in the file, used by expenses/income/transfers


class BackupTransfer(TransferIn):
    made_on: date


class BackupExpense(TaggedExpense):
    split_id: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")


class BackupIncome(IncomeBase):
    pass


class BackupRecurring(BaseModel):
    amount: float = Field(gt=0, le=MAX_MONEY)
    category: CategoryName
    description: str = Field(min_length=1, max_length=100)
    account_id: int | None = None
    day_of_month: int = Field(ge=1, le=31)
    next_due: date
    active: bool = True


BackupMonth = Annotated[str, Field(pattern=r"^20\d{2}-(0[1-9]|1[0-2])$")]


class BackupCategoryBudget(BaseModel):
    category: CategoryName
    monthly_amount: float = Field(gt=0, le=MAX_MONEY)
    carry_from: BackupMonth | None = None
    carry_base: float = Field(default=0, ge=0, le=MAX_MONEY)


class BackupContribution(ContributionIn):
    made_on: date


class BackupGoal(GoalIn):
    contributions: list[BackupContribution] = Field(default_factory=list, max_length=5000)


class BackupLoan(LoanIn):
    pass


class BackupFile(BaseModel):
    """Everything of one user, except login data, receipt photos and the household."""
    format: Literal["smart-expense-tracker-backup"]
    version: Literal[1]
    exported_at: datetime
    currency: Currency
    categories: list[BackupCategory] = Field(default_factory=list, max_length=30)
    accounts: list[BackupAccount] = Field(default_factory=list, max_length=50)
    transfers: list[BackupTransfer] = Field(default_factory=list, max_length=20_000)
    expenses: list[BackupExpense] = Field(default_factory=list, max_length=100_000)
    income: list[BackupIncome] = Field(default_factory=list, max_length=20_000)
    recurring: list[BackupRecurring] = Field(default_factory=list, max_length=200)
    monthly_budget: float | None = Field(default=None, gt=0, le=MAX_MONEY)
    monthly_budget_carry_from: BackupMonth | None = None
    monthly_budget_carry_base: float = Field(default=0, ge=0, le=MAX_MONEY)
    category_budgets: list[BackupCategoryBudget] = Field(default_factory=list, max_length=60)
    goals: list[BackupGoal] = Field(default_factory=list, max_length=50)
    loans: list[BackupLoan] = Field(default_factory=list, max_length=20)
    dismissed_suggestions: list[str] = Field(default_factory=list, max_length=1000)

    @model_validator(mode="after")
    def references_exist(self):
        """Accounts and categories used in the file must be in the file (or built in)."""
        account_ids = {account.id for account in self.accounts}
        if len(account_ids) != len(self.accounts):
            raise ValueError("Two accounts have the same id")
        used_accounts = {item.account_id for item in [*self.expenses, *self.income,
                                                      *self.recurring]}
        used_accounts |= {t.from_account_id for t in self.transfers}
        used_accounts |= {t.to_account_id for t in self.transfers}
        if missing := used_accounts - account_ids - {None}:
            raise ValueError(f"Unknown account id(s): {sorted(missing)}")
        names = {c.name for c in self.categories} | {c.value for c in Category}
        used = {item.category for item in [*self.expenses, *self.recurring,
                                           *self.category_budgets]}
        if missing_names := used - names:
            raise ValueError(f"Unknown categories: {sorted(missing_names)}")
        return self


class RestoreResult(BaseModel):
    expenses: int
    income: int
    accounts: int
    goals: int
    loans: int
    receipts_removed: int     # photos are not in the file: the old ones are gone


# ---------- Bank SMS ----------

SmsStatus = Literal["added", "check", "ignored", "removed"]


class SmsLinkStatus(BaseModel):
    """Is a phone linked, and when did it last send something?"""
    enabled: bool
    created_at: datetime | None = None
    last_used_at: datetime | None = None


class SmsLinkCreated(BaseModel):
    """Shown ONCE: the personal key and the address the phone sends the SMS to."""
    key: str
    inbox_url: str


class SmsText(BaseModel):
    """One SMS, as the phone (or the paste box) sends it."""
    text: str = Field(min_length=1, max_length=1000)
    sender: str | None = Field(default=None, max_length=40)


class SmsResult(BaseModel):
    """What happened to one SMS: short, for the phone automation's log."""
    id: int
    status: SmsStatus
    reason: str = ""
    duplicate: bool = False         # this SMS was already received: nothing added again
    amount: float | None = None
    currency: str | None = None
    merchant: str | None = None
    expense_id: int | None = None


class SmsMessageRead(BaseModel):
    """A received SMS for the app's list: what was read, and the expense it became."""
    id: int
    received_at: datetime
    sender: str | None
    text: str                       # card numbers and the balance are hidden
    kind: str
    status: SmsStatus
    reason: str
    amount: float | None
    currency: str | None
    merchant: str | None
    card_last4: str | None
    paid_at: datetime | None
    expense_id: int | None
    income_id: int | None
    category: str | None = None     # of the expense it became
    description: str | None = None  # the expense's description (the "reason" the user can edit)


class SmsAdd(BaseModel):
    """Add an SMS that was not added automatically (optionally with another category / text)."""
    category: CategoryName | None = None
    description: str | None = Field(default=None, min_length=1, max_length=100)


class SmsList(BaseModel):
    messages: list[SmsMessageRead]
    counts: dict[str, int]          # how many per status, for the tabs
