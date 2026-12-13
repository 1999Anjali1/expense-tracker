"""Shared household: members and roles, invites, shared expenses, balances, settling up.

Rules:
- A user is in at most one household. Whoever creates it is the owner.
- Only the owner invites, removes members, hands over ownership, renames and deletes.
- An expense or payment can be changed by whoever added it, or by the owner.
- You can leave (or be removed) only when your balance is settled.
"""
import secrets
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.models import (
    Household,
    HouseholdInvite,
    HouseholdMember,
    Settlement,
    SharedExpense,
    SharedExpenseShare,
    User,
)
from app.schemas import (
    Debt,
    HouseholdView,
    InviteRead,
    MemberRead,
    SettlementIn,
    SharedExpenseIn,
    SharedExpenseRead,
    ShareRead,
)
from app.services.expense_service import month_range
from app.services.session_service import as_utc, hash_token

INVITE_DAYS = 7
MAX_PENDING_INVITES = 10
CENT = 0.005                       # balances closer to 0 than half a cent count as settled


class HouseholdError(Exception):
    """A rule was broken. `status` is the HTTP status the router should answer with."""

    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def not_found(what: str = "Household") -> HouseholdError:
    return HouseholdError(404, f"{what} not found")


# ---------- Pure money rules ----------
def split_equally(amount: float, people: int) -> list[float]:
    """100 between 3 -> [33.34, 33.33, 33.33]: the shares always add up to the amount."""
    cents = round(amount * 100)
    base, extra = divmod(cents, people)
    return [(base + (1 if i < extra else 0)) / 100 for i in range(people)]


def simplify_debts(balances: dict[int, float]) -> list[Debt]:
    """The fewest payments that settle everyone: the biggest debtor pays the biggest
    creditor, repeatedly. (+ balance = is owed money, - = owes money.)"""
    owed = sorted(((b, uid) for uid, b in balances.items() if b > CENT), reverse=True)
    owing = sorted(((-b, uid) for uid, b in balances.items() if b < -CENT), reverse=True)
    debts, i, j = [], 0, 0
    creditors = [list(x) for x in owed]
    debtors = [list(x) for x in owing]
    while i < len(debtors) and j < len(creditors):
        pay = round(min(debtors[i][0], creditors[j][0]), 2)
        if pay > 0:
            debts.append(Debt(from_user_id=debtors[i][1], to_user_id=creditors[j][1], amount=pay))
        debtors[i][0] -= pay
        creditors[j][0] -= pay
        if debtors[i][0] <= CENT:
            i += 1
        if creditors[j][0] <= CENT:
            j += 1
    return debts


# ---------- Membership ----------
def membership(db: Session, user_id: int) -> HouseholdMember | None:
    return db.scalar(select(HouseholdMember).where(HouseholdMember.user_id == user_id))


def require_member(db: Session, user_id: int) -> HouseholdMember:
    member = membership(db, user_id)
    if member is None:
        raise HouseholdError(404, "You are not in a household")
    return member


def require_owner(db: Session, user_id: int) -> HouseholdMember:
    member = require_member(db, user_id)
    if member.role != "owner":
        raise HouseholdError(403, "Only the owner of the household can do this")
    return member


def member_ids(db: Session, household_id: int) -> list[int]:
    return list(db.scalars(select(HouseholdMember.user_id)
                           .where(HouseholdMember.household_id == household_id)
                           .order_by(HouseholdMember.joined_at, HouseholdMember.id)))


def balances(db: Session, household_id: int) -> dict[int, float]:
    """paid - own shares + payments made - payments received, per member (grouped queries)."""
    result: dict[int, float] = defaultdict(float)

    def add(rows, sign: int) -> None:
        for user_id, total in rows:
            if user_id is not None:
                result[user_id] += sign * float(total or 0)

    add(db.execute(select(SharedExpense.paid_by_id, func.sum(SharedExpense.amount))
                   .where(SharedExpense.household_id == household_id)
                   .group_by(SharedExpense.paid_by_id)).all(), +1)
    add(db.execute(select(SharedExpenseShare.user_id, func.sum(SharedExpenseShare.amount))
                   .join(SharedExpense, SharedExpense.id == SharedExpenseShare.expense_id)
                   .where(SharedExpense.household_id == household_id)
                   .group_by(SharedExpenseShare.user_id)).all(), -1)
    add(db.execute(select(Settlement.from_user_id, func.sum(Settlement.amount))
                   .where(Settlement.household_id == household_id)
                   .group_by(Settlement.from_user_id)).all(), +1)
    add(db.execute(select(Settlement.to_user_id, func.sum(Settlement.amount))
                   .where(Settlement.household_id == household_id)
                   .group_by(Settlement.to_user_id)).all(), -1)
    return {user_id: round(value, 2) for user_id, value in result.items()}


def view(db: Session, user_id: int, now: datetime) -> HouseholdView | None:
    me = membership(db, user_id)
    if me is None:
        return None
    household = db.get(Household, me.household_id)
    assert household is not None
    rows = db.execute(select(HouseholdMember, User.email)
                      .join(User, User.id == HouseholdMember.user_id)
                      .where(HouseholdMember.household_id == household.id)
                      .order_by(HouseholdMember.joined_at, HouseholdMember.id)).all()
    totals = balances(db, household.id)
    members = [MemberRead(user_id=m.user_id, email=email, role=m.role,
                          balance=totals.get(m.user_id, 0.0)) for m, email in rows]
    current = {m.user_id for m in members}
    invites: list[InviteRead] = []
    if me.role == "owner":
        invites = [InviteRead(id=i.id, email=i.email, expires_at=as_utc(i.expires_at))
                   for i in pending_invites(db, household.id, now)]
    return HouseholdView(
        id=household.id, name=household.name, my_role=me.role, members=members,
        debts=simplify_debts({uid: b for uid, b in totals.items() if uid in current}),
        invites=invites,
    )


def create(db: Session, user_id: int, name: str) -> Household:
    if membership(db, user_id) is not None:
        raise HouseholdError(409, "You are already in a household")
    household = Household(name=name)
    db.add(household)
    db.flush()
    db.add(HouseholdMember(household_id=household.id, user_id=user_id, role="owner"))
    db.commit()
    return household


def rename(db: Session, user_id: int, name: str) -> None:
    owner = require_owner(db, user_id)
    household = db.get(Household, owner.household_id)
    assert household is not None
    household.name = name
    db.commit()


def _delete_household(db: Session, household_id: int) -> None:
    expense_ids = select(SharedExpense.id).where(SharedExpense.household_id == household_id)
    db.execute(delete(SharedExpenseShare).where(SharedExpenseShare.expense_id.in_(expense_ids)))
    for table in (SharedExpense, Settlement, HouseholdInvite, HouseholdMember):
        db.execute(delete(table).where(table.household_id == household_id))
    db.execute(delete(Household).where(Household.id == household_id))


def delete_household(db: Session, user_id: int) -> None:
    owner = require_owner(db, user_id)
    _delete_household(db, owner.household_id)
    db.commit()


def _require_settled(db: Session, household_id: int, user_id: int, who: str) -> None:
    balance = balances(db, household_id).get(user_id, 0.0)
    if abs(balance) > CENT:
        raise HouseholdError(400, f"{who} must settle up first (balance {balance:+.2f})")


def leave(db: Session, user_id: int) -> None:
    me = require_member(db, user_id)
    others = [uid for uid in member_ids(db, me.household_id) if uid != user_id]
    if me.role == "owner" and others:
        raise HouseholdError(400, "Make someone else the owner before you leave")
    _require_settled(db, me.household_id, user_id, "You")
    if not others:
        _delete_household(db, me.household_id)       # the last person turns off the lights
    else:
        db.delete(me)
    db.commit()


def remove_member(db: Session, owner_id: int, target_id: int) -> None:
    owner = require_owner(db, owner_id)
    if target_id == owner_id:
        raise HouseholdError(400, "Use 'Leave' to remove yourself")
    target = membership(db, target_id)
    if target is None or target.household_id != owner.household_id:
        raise not_found("Member")
    _require_settled(db, owner.household_id, target_id, "This member")
    db.delete(target)
    db.commit()


def make_owner(db: Session, owner_id: int, target_id: int) -> None:
    owner = require_owner(db, owner_id)
    target = membership(db, target_id)
    if target is None or target.household_id != owner.household_id or target_id == owner_id:
        raise not_found("Member")
    owner.role, target.role = "member", "owner"
    db.commit()


# ---------- Invites ----------
def pending_invites(db: Session, household_id: int, now: datetime) -> list[HouseholdInvite]:
    invites = db.scalars(select(HouseholdInvite)
                         .where(HouseholdInvite.household_id == household_id,
                                HouseholdInvite.accepted_at.is_(None))
                         .order_by(HouseholdInvite.id))
    return [i for i in invites if as_utc(i.expires_at) > now]


def invite(db: Session, owner_id: int, email: str, now: datetime) -> tuple[HouseholdInvite, str]:
    """Returns the invite and the raw token (for the link). A new invite for the same email
    replaces the old one."""
    owner = require_owner(db, owner_id)
    emails_in = set(db.scalars(select(User.email).join(
        HouseholdMember, HouseholdMember.user_id == User.id)
        .where(HouseholdMember.household_id == owner.household_id)))
    if email in emails_in:
        raise HouseholdError(409, "This person is already in your household")
    db.execute(delete(HouseholdInvite).where(HouseholdInvite.household_id == owner.household_id,
                                             HouseholdInvite.email == email,
                                             HouseholdInvite.accepted_at.is_(None)))
    if len(pending_invites(db, owner.household_id, now)) >= MAX_PENDING_INVITES:
        raise HouseholdError(400, "Too many open invites. Cancel some first.")
    raw = secrets.token_urlsafe(32)
    row = HouseholdInvite(household_id=owner.household_id, email=email,
                          token_hash=hash_token(raw), invited_by_id=owner_id, created_at=now,
                          expires_at=now + timedelta(days=INVITE_DAYS))
    db.add(row)
    db.commit()
    db.refresh(row)
    return row, raw


def cancel_invite(db: Session, owner_id: int, invite_id: int) -> None:
    owner = require_owner(db, owner_id)
    row = db.get(HouseholdInvite, invite_id)
    if row is None or row.household_id != owner.household_id:
        raise not_found("Invite")
    db.delete(row)
    db.commit()


def _valid_invite(db: Session, raw: str, now: datetime) -> HouseholdInvite:
    row = db.scalar(select(HouseholdInvite).where(HouseholdInvite.token_hash == hash_token(raw)))
    if row is None or row.accepted_at is not None or as_utc(row.expires_at) <= now:
        raise HouseholdError(400, "This invite is not valid or has expired. Ask for a new one.")
    return row


def preview_invite(db: Session, raw: str, now: datetime) -> tuple[HouseholdInvite, str]:
    row = _valid_invite(db, raw, now)
    household = db.get(Household, row.household_id)
    assert household is not None
    return row, household.name


def join(db: Session, user: User, raw: str, now: datetime) -> None:
    """The invite works only for the email it was sent to, so a forwarded link is useless."""
    row = _valid_invite(db, raw, now)
    if user.email != row.email:
        raise HouseholdError(403, f"This invite is for {row.email}. Log in with that account.")
    if membership(db, user.id) is not None:
        raise HouseholdError(409, "You are already in a household. Leave it first.")
    db.add(HouseholdMember(household_id=row.household_id, user_id=user.id, role="member"))
    row.accepted_at = now
    db.commit()


# ---------- Shared expenses ----------
def _check_people(db: Session, household_id: int, data: SharedExpenseIn,
                  user_id: int) -> tuple[int, list[int]]:
    members = member_ids(db, household_id)
    payer = data.paid_by_id or user_id
    split = list(dict.fromkeys(data.split_between)) if data.split_between else members
    if payer not in members or any(uid not in members for uid in split):
        raise HouseholdError(422, "Everyone in the expense must be a member of the household")
    return payer, split


def _shares(expense: SharedExpense, split: list[int]) -> list[SharedExpenseShare]:
    return [SharedExpenseShare(expense_id=expense.id, user_id=uid, amount=amount)
            for uid, amount in zip(split, split_equally(expense.amount, len(split)), strict=True)]


def _read(expense: SharedExpense, shares: list[SharedExpenseShare]) -> SharedExpenseRead:
    return SharedExpenseRead(
        id=expense.id, amount=expense.amount, category=expense.category,
        description=expense.description, spent_on=expense.spent_on,
        paid_by_id=expense.paid_by_id, created_by_id=expense.created_by_id,
        shares=[ShareRead(user_id=s.user_id, amount=s.amount) for s in shares],
    )


def list_expenses(db: Session, user_id: int, month: str) -> list[SharedExpenseRead]:
    me = require_member(db, user_id)
    start, end = month_range(month)
    expenses = list(db.scalars(select(SharedExpense)
                               .where(SharedExpense.household_id == me.household_id,
                                      SharedExpense.spent_on >= start,
                                      SharedExpense.spent_on < end)
                               .order_by(SharedExpense.spent_on.desc(), SharedExpense.id.desc())))
    shares: dict[int, list[SharedExpenseShare]] = defaultdict(list)
    if expenses:
        for share in db.scalars(select(SharedExpenseShare)
                                .where(SharedExpenseShare.expense_id.in_([e.id for e in expenses]))
                                .order_by(SharedExpenseShare.id)):
            shares[share.expense_id].append(share)
    return [_read(e, shares[e.id]) for e in expenses]


def add_expense(db: Session, user_id: int, data: SharedExpenseIn) -> SharedExpenseRead:
    me = require_member(db, user_id)
    payer, split = _check_people(db, me.household_id, data, user_id)
    expense = SharedExpense(household_id=me.household_id, paid_by_id=payer, created_by_id=user_id,
                            amount=data.amount, category=data.category,
                            description=data.description, spent_on=data.spent_on)
    db.add(expense)
    db.flush()
    shares = _shares(expense, split)
    db.add_all(shares)
    db.commit()
    return _read(expense, shares)


def _editable_expense(db: Session, user_id: int, expense_id: int) -> tuple[SharedExpense,
                                                                          HouseholdMember]:
    me = require_member(db, user_id)
    expense = db.get(SharedExpense, expense_id)
    if expense is None or expense.household_id != me.household_id:
        raise not_found("Shared expense")
    if expense.created_by_id != user_id and me.role != "owner":
        raise HouseholdError(403, "Only the person who added it (or the owner) can change it")
    return expense, me


def update_expense(db: Session, user_id: int, expense_id: int,
                   data: SharedExpenseIn) -> SharedExpenseRead:
    expense, me = _editable_expense(db, user_id, expense_id)
    payer, split = _check_people(db, me.household_id, data, expense.paid_by_id or user_id)
    expense.paid_by_id, expense.amount, expense.category = payer, data.amount, data.category
    expense.description, expense.spent_on = data.description, data.spent_on
    db.execute(delete(SharedExpenseShare).where(SharedExpenseShare.expense_id == expense.id))
    shares = _shares(expense, split)
    db.add_all(shares)
    db.commit()
    return _read(expense, shares)


def delete_expense(db: Session, user_id: int, expense_id: int) -> None:
    expense, _ = _editable_expense(db, user_id, expense_id)
    db.execute(delete(SharedExpenseShare).where(SharedExpenseShare.expense_id == expense.id))
    db.delete(expense)
    db.commit()


# ---------- Settling up ----------
def list_settlements(db: Session, user_id: int) -> list[Settlement]:
    me = require_member(db, user_id)
    return list(db.scalars(select(Settlement).where(Settlement.household_id == me.household_id)
                           .order_by(Settlement.made_on.desc(), Settlement.id.desc()).limit(50)))


def settle(db: Session, user_id: int, data: SettlementIn) -> Settlement:
    """Record that YOU paid another member."""
    me = require_member(db, user_id)
    if data.to_user_id == user_id or data.to_user_id not in member_ids(db, me.household_id):
        raise HouseholdError(422, "Choose another member of the household")
    row = Settlement(household_id=me.household_id, from_user_id=user_id, **data.model_dump())
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def delete_settlement(db: Session, user_id: int, settlement_id: int) -> None:
    me = require_member(db, user_id)
    row = db.get(Settlement, settlement_id)
    if row is None or row.household_id != me.household_id:
        raise not_found("Payment")
    if row.from_user_id != user_id and me.role != "owner":
        raise HouseholdError(403, "Only the person who paid (or the owner) can delete it")
    db.delete(row)
    db.commit()


# ---------- When a user deletes their account ----------
def forget_user(db: Session, user_id: int) -> None:
    """Called before a user is deleted (no commit here). Their household keeps its history
    ("former member"); if they were the last member, the household goes too; if they were
    the owner, the member who joined earliest becomes the owner."""
    me = membership(db, user_id)
    if me is not None:
        others = [uid for uid in member_ids(db, me.household_id) if uid != user_id]
        if not others:
            _delete_household(db, me.household_id)
        else:
            if me.role == "owner":
                db.execute(update(HouseholdMember)
                           .where(HouseholdMember.household_id == me.household_id,
                                  HouseholdMember.user_id == others[0]).values(role="owner"))
            db.execute(delete(HouseholdMember).where(HouseholdMember.id == me.id))
    for column in (SharedExpense.paid_by_id, SharedExpense.created_by_id):
        db.execute(update(SharedExpense).where(column == user_id).values({column.key: None}))
    db.execute(update(SharedExpenseShare).where(SharedExpenseShare.user_id == user_id)
               .values(user_id=None))
    for column in (Settlement.from_user_id, Settlement.to_user_id):
        db.execute(update(Settlement).where(column == user_id).values({column.key: None}))
    db.execute(update(HouseholdInvite).where(HouseholdInvite.invited_by_id == user_id)
               .values(invited_by_id=None))


def today_month() -> str:
    return date.today().strftime("%Y-%m")


def now() -> datetime:
    return datetime.now(UTC)
