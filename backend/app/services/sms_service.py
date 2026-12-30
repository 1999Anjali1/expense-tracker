"""Bank SMS -> expenses.

A phone automation (iPhone Shortcuts, Android MacroDroid) sends each bank SMS to the app with
the user's personal SMS key. Payments are added as expenses straight away (no approval needed),
refunds as income; anything unclear waits in a "Please check" list, and one-time passwords,
declined payments and adverts are ignored. Every SMS stays visible with what was read from it,
so a wrong or spam one can be removed with one click.
"""
import hashlib
import secrets
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Expense, Income, IncomeSource, MerchantRule, SmsLink, SmsMessage, User
from app.schemas import ExpenseCreate, IncomeCreate, SmsMessageRead
from app.services import category_service, expense_service, income_service, rate_service
from app.services.session_service import hash_token
from app.services.sms_parser import ParsedSms, guess_category, mask, mask_code, merchant_key, parse

MAX_PER_DAY = 200   # a broken automation must not flood the account


class TooManyMessages(Exception):
    pass


# ---------- The phone link (personal key) ----------

def create_link(db: Session, user_id: int, now: datetime) -> str:
    """A new key; the old one (if any) stops working. Returns the key: it is shown only once."""
    raw = "sms_" + secrets.token_urlsafe(24)
    db.execute(delete(SmsLink).where(SmsLink.user_id == user_id))
    db.add(SmsLink(user_id=user_id, token_hash=hash_token(raw), created_at=now))
    db.commit()
    return raw


def get_link(db: Session, user_id: int) -> SmsLink | None:
    return db.scalar(select(SmsLink).where(SmsLink.user_id == user_id))


def delete_link(db: Session, user_id: int) -> None:
    db.execute(delete(SmsLink).where(SmsLink.user_id == user_id))
    db.commit()


def user_for_key(db: Session, raw: str, now: datetime) -> User | None:
    link = db.scalar(select(SmsLink).where(SmsLink.token_hash == hash_token(raw)))
    if link is None:
        return None
    link.last_used_at = now
    return db.get(User, link.user_id)


# ---------- Receiving an SMS ----------

def receive(db: Session, user: User, text: str, sender: str | None,
            now: datetime) -> tuple[SmsMessage, bool]:
    """Read the SMS and act on it. Returns (message, duplicate)."""
    parsed = parse(text, home=user.currency)   # the user's currency settles "$", "Rs"…
    fingerprint = _fingerprint(parsed, text)
    old = db.scalar(select(SmsMessage).where(SmsMessage.user_id == user.id,
                                             SmsMessage.fingerprint == fingerprint))
    if old is not None:                      # sent twice (or the bank sent it twice)
        db.commit()                          # keeps the link's "last used"
        return old, True
    if _received_since(db, user.id, now - timedelta(days=1)) >= MAX_PER_DAY:
        raise TooManyMessages

    shown = mask(text)
    if parsed.reason == "One-time password":
        shown = mask_code(shown)
    message = SmsMessage(
        user_id=user.id, received_at=now, sender=(sender or "").strip()[:40] or None,
        text=shown, kind=parsed.kind, status="ignored", reason=parsed.reason,
        amount=parsed.amount, currency=parsed.currency, merchant=parsed.merchant,
        card_last4=parsed.card_last4, paid_at=parsed.paid_at, fingerprint=fingerprint)
    db.add(message)
    db.flush()

    if parsed.kind == "payment":
        _add_expense(db, user, message)
    elif parsed.kind in ("refund", "income"):
        _add_income(db, user, message)
    elif parsed.kind == "withdrawal":
        _check(message, "ATM cash withdrawal: add it as an expense if you like")
    elif parsed.kind == "unclear":
        _check(message, parsed.reason)
    db.commit()
    db.refresh(message)
    return message, False


def _add_expense(db: Session, user: User, message: SmsMessage,
                 category: str | None = None, description: str | None = None) -> None:
    """Make the expense. If something is missing (e.g. no exchange rate), it waits for a check."""
    if message.amount is None or message.currency is None:
        _check(message, "No amount found")
        return
    category = category or category_for(db, user.id, message.merchant)
    data = ExpenseCreate(
        amount=message.amount, category=category,
        description=description or message.merchant or "Card payment",
        spent_on=message.paid_at.date() if message.paid_at else date.today(),
        original_currency=message.currency, original_amount=message.amount)
    try:
        category_service.ensure_exist(db, user.id, [data.category])
    except category_service.UnknownCategory:
        data.category = "Other"
    try:
        rate_service.convert(db, data, user.currency)
    except rate_service.RateUnavailable:
        _check(message, f"No exchange rate for {message.currency} yet")
        return
    expense = expense_service.create_expense(db, user.id, data)
    expense.source = "sms"
    message.expense_id = expense.id
    message.status, message.reason = "added", ""


def _add_income(db: Session, user: User, message: SmsMessage) -> None:
    """A refund or money received (salary, a transfer from someone) becomes income."""
    refund = message.kind == "refund"
    if message.amount is None or message.currency != user.currency:
        _check(message, ("Refund" if refund else "Money received")
               + " in another currency: add it yourself")
        return
    if refund:
        description = f"Refund: {message.merchant}" if message.merchant else "Refund"
    else:
        description = f"From {message.merchant}" if message.merchant else "Money received"
    income = income_service.create_income(db, user.id, IncomeCreate(
        amount=message.amount, source=IncomeSource.OTHER,
        description=description[:100],
        received_on=message.paid_at.date() if message.paid_at else date.today()))
    message.income_id = income.id
    message.status, message.reason = "added", ""


def _check(message: SmsMessage, reason: str) -> None:
    message.status, message.reason = "check", reason[:120]


def _fingerprint(parsed: ParsedSms, text: str) -> str:
    """The same payment is added once, even if the SMS arrives twice. When the SMS has no
    amount or time to compare, the text itself is compared."""
    if parsed.amount is not None and parsed.paid_at is not None:
        key = f"{parsed.kind}|{parsed.card_last4}|{parsed.amount:.2f}|{parsed.currency}|" \
              f"{parsed.paid_at.isoformat()}|{parsed.merchant}"
    else:
        key = " ".join(text.split()).lower()
    return hashlib.sha256(key.encode()).hexdigest()


def _received_since(db: Session, user_id: int, since: datetime) -> int:
    return db.scalar(select(func.count()).select_from(SmsMessage)
                     .where(SmsMessage.user_id == user_id, SmsMessage.received_at >= since)) or 0


# ---------- Categories by shop ----------

def category_for(db: Session, user_id: int, merchant: str | None) -> str:
    """What the user taught us first ("Talabat is Food"), else a built-in guess."""
    if merchant:
        key = merchant_key(merchant)
        rule = db.scalar(select(MerchantRule).where(MerchantRule.user_id == user_id,
                                                    MerchantRule.merchant_key == key))
        if rule is not None:
            return rule.category
    return guess_category(merchant)


def learn(db: Session, expense: Expense, old_category: str) -> None:
    """The user changed the category of an SMS expense: remember it for that shop."""
    if expense.source != "sms" or expense.category == old_category:
        return
    message = db.scalar(select(SmsMessage).where(SmsMessage.expense_id == expense.id))
    if message is None or not message.merchant:
        return
    key = merchant_key(message.merchant)
    rule = db.scalar(select(MerchantRule).where(MerchantRule.user_id == expense.user_id,
                                                MerchantRule.merchant_key == key))
    if rule is None:
        db.add(MerchantRule(user_id=expense.user_id, merchant_key=key, category=expense.category))
    else:
        rule.category = expense.category
    db.commit()


# ---------- The list in the app ----------

def list_messages(db: Session, user_id: int, status: str | None) -> list[SmsMessage]:
    query = select(SmsMessage).where(SmsMessage.user_id == user_id)
    if status:
        query = query.where(SmsMessage.status == status)
    return list(db.scalars(query.order_by(SmsMessage.received_at.desc(), SmsMessage.id.desc())
                           .limit(200)))


def get_message(db: Session, user_id: int, message_id: int) -> SmsMessage | None:
    return db.scalar(select(SmsMessage).where(SmsMessage.id == message_id,
                                              SmsMessage.user_id == user_id))


def counts(db: Session, user_id: int) -> dict[str, int]:
    rows = db.execute(select(SmsMessage.status, func.count()).where(SmsMessage.user_id == user_id)
                      .group_by(SmsMessage.status))
    return {status: count for status, count in rows}


def remove(db: Session, message: SmsMessage) -> None:
    """Spam or wrong: the expense (or refund) it made goes away; the SMS stays as 'removed'."""
    if message.expense_id is not None:
        expense = db.get(Expense, message.expense_id)
        if expense is not None:
            expense_service.delete_expense(db, expense)
    if message.income_id is not None:
        income = db.get(Income, message.income_id)
        if income is not None:
            db.delete(income)
    message.expense_id = message.income_id = None
    message.status = "removed"
    message.reason = "Removed by you"
    db.commit()


def add(db: Session, user: User, message: SmsMessage, category: str | None,
        description: str | None) -> None:
    """Add an SMS that is waiting, ignored or removed. A withdrawal or unclear SMS becomes an
    expense when the user says so."""
    if message.status == "added":
        return
    _add_expense(db, user, message, category, description)
    db.commit()


def update_expense(db: Session, message: SmsMessage, category: str | None,
                   description: str | None) -> bool:
    """Change the reason (description) and/or category of the expense this SMS made.
    A new category is remembered for the shop. False when the SMS has no expense."""
    expense = db.get(Expense, message.expense_id) if message.expense_id is not None else None
    if expense is None:
        return False
    old_category = expense.category
    if description:
        expense.description = description
    if category:
        expense.category = category
    db.commit()
    learn(db, expense, old_category)
    return True


def to_read(db: Session, message: SmsMessage) -> SmsMessageRead:
    read = SmsMessageRead.model_validate(message, from_attributes=True)
    if message.expense_id is not None:
        expense = db.get(Expense, message.expense_id)
        if expense is not None:
            read.category, read.description = expense.category, expense.description
    return read


def now() -> datetime:
    return datetime.now(UTC)
