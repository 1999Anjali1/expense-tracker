"""Accounts (wallets) and transfers. Balances are calculated, never stored."""
from collections.abc import Iterable

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.models import Account, Expense, Income, RecurringExpense, Transfer
from app.schemas import AccountIn, AccountRead, AccountsOverview, TransferIn


class AccountNotFound(Exception):
    """An account id that does not exist or belongs to someone else."""


class TransferError(Exception):
    pass


def ensure_owned(db: Session, user_id: int, account_ids: Iterable[int | None]) -> None:
    """Every id given (None is fine = no account) must be one of this user's accounts."""
    wanted = {account_id for account_id in account_ids if account_id is not None}
    if not wanted:
        return
    found = set(db.scalars(select(Account.id).where(Account.user_id == user_id,
                                                    Account.id.in_(wanted))))
    if found != wanted:
        raise AccountNotFound


def _sums(db: Session, amount, account_col, *where) -> dict[int, tuple[float, int]]:
    """{account id: (total amount, number of rows)} with ONE grouped query."""
    rows = db.execute(select(account_col, func.sum(amount), func.count())
                      .where(account_col.is_not(None), *where).group_by(account_col)).all()
    return {account_id: (float(total or 0), count) for account_id, total, count in rows}


def overview(db: Session, user_id: int) -> AccountsOverview:
    """All accounts with balances: four grouped queries in total, however many accounts."""
    accounts = list(db.scalars(select(Account).where(Account.user_id == user_id)
                               .order_by(Account.id)))
    income = _sums(db, Income.amount, Income.account_id, Income.user_id == user_id)
    spent = _sums(db, Expense.amount, Expense.account_id, Expense.user_id == user_id)
    sent = _sums(db, Transfer.amount, Transfer.from_account_id, Transfer.user_id == user_id)
    received = _sums(db, Transfer.amount, Transfer.to_account_id, Transfer.user_id == user_id)

    result = []
    for account in accounts:
        def get(table: dict[int, tuple[float, int]], key: int = account.id) -> tuple[float, int]:
            return table.get(key, (0.0, 0))
        money_in = get(income)[0] + get(received)[0]
        money_out = get(spent)[0] + get(sent)[0]
        count = get(income)[1] + get(spent)[1] + get(sent)[1] + get(received)[1]
        result.append(AccountRead(
            id=account.id, name=account.name, kind=account.kind,
            opening_balance=account.opening_balance, money_in=round(money_in, 2),
            money_out=round(money_out, 2),
            balance=round(account.opening_balance + money_in - money_out, 2),
            transactions=count,
        ))
    return AccountsOverview(accounts=result,
                            net_worth=round(sum(a.balance for a in result), 2))


def get_account(db: Session, user_id: int, account_id: int) -> Account | None:
    return db.scalar(select(Account).where(Account.id == account_id, Account.user_id == user_id))


def create_account(db: Session, user_id: int, data: AccountIn) -> Account:
    account = Account(user_id=user_id, **data.model_dump())
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def update_account(db: Session, account: Account, data: AccountIn) -> Account:
    for field, value in data.model_dump().items():
        setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return account


def delete_account(db: Session, account: Account) -> None:
    """Expenses, income and recurring items KEEP existing, just without an account.
    Transfers to or from it are deleted (they make no sense without it).
    Done explicitly, because SQLite does not enforce ON DELETE by default."""
    for table in (Expense, Income, RecurringExpense):
        db.execute(update(table).where(table.account_id == account.id).values(account_id=None))
    db.execute(delete(Transfer).where(or_(Transfer.from_account_id == account.id,
                                          Transfer.to_account_id == account.id)))
    db.delete(account)
    db.commit()


def list_transfers(db: Session, user_id: int, account_id: int | None = None,
                   limit: int = 50) -> list[Transfer]:
    query = select(Transfer).where(Transfer.user_id == user_id)
    if account_id is not None:
        query = query.where(or_(Transfer.from_account_id == account_id,
                                Transfer.to_account_id == account_id))
    return list(db.scalars(query.order_by(Transfer.made_on.desc(), Transfer.id.desc())
                           .limit(limit)))


def create_transfer(db: Session, user_id: int, data: TransferIn) -> Transfer:
    if data.from_account_id == data.to_account_id:
        raise TransferError("Choose two different accounts")
    ensure_owned(db, user_id, [data.from_account_id, data.to_account_id])
    transfer = Transfer(user_id=user_id, **data.model_dump())
    transfer.note = transfer.note.strip()
    db.add(transfer)
    db.commit()
    db.refresh(transfer)
    return transfer


def get_transfer(db: Session, user_id: int, transfer_id: int) -> Transfer | None:
    return db.scalar(select(Transfer).where(Transfer.id == transfer_id,
                                            Transfer.user_id == user_id))


def delete_transfer(db: Session, transfer: Transfer) -> None:
    db.delete(transfer)
    db.commit()
