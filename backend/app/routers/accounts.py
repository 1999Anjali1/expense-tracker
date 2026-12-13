"""HTTP endpoints for accounts (wallets) and transfers. Every endpoint needs a login."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser, DbSession
from app.models import Account
from app.schemas import AccountIn, AccountRead, AccountsOverview, TransferIn, TransferRead
from app.services import account_service

router = APIRouter(prefix="/api", tags=["accounts"])


def check_accounts(db: Session, user_id: int, *account_ids: int | None) -> None:
    """Used by other routers too: refuse account ids that are not the user's."""
    try:
        account_service.ensure_owned(db, user_id, account_ids)
    except account_service.AccountNotFound:
        raise HTTPException(status_code=422, detail="This account does not exist") from None


def get_account_or_404(account_id: int, user: CurrentUser, db: DbSession) -> Account:
    account = account_service.get_account(db, user.id, account_id)
    if account is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Account not found")
    return account


FoundAccount = Annotated[Account, Depends(get_account_or_404)]


def read(db: Session, user_id: int, account_id: int) -> AccountRead:
    return next(a for a in account_service.overview(db, user_id).accounts if a.id == account_id)


@router.get("/accounts", response_model=AccountsOverview)
def list_accounts(user: CurrentUser, db: DbSession):
    """Every account with its balance, and the total (net worth)."""
    return account_service.overview(db, user.id)


@router.post("/accounts", response_model=AccountRead, status_code=status.HTTP_201_CREATED)
def create_account(data: AccountIn, user: CurrentUser, db: DbSession):
    return read(db, user.id, account_service.create_account(db, user.id, data).id)


@router.put("/accounts/{account_id}", response_model=AccountRead)
def update_account(data: AccountIn, account: FoundAccount, user: CurrentUser, db: DbSession):
    account_service.update_account(db, account, data)
    return read(db, user.id, account.id)


@router.delete("/accounts/{account_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(account: FoundAccount, db: DbSession) -> None:
    """Its expenses and income stay (without an account); its transfers are deleted."""
    account_service.delete_account(db, account)


@router.get("/transfers", response_model=list[TransferRead])
def list_transfers(user: CurrentUser, db: DbSession,
                   account_id: Annotated[int | None, Query()] = None):
    return account_service.list_transfers(db, user.id, account_id)


@router.post("/transfers", response_model=TransferRead, status_code=status.HTTP_201_CREATED)
def create_transfer(data: TransferIn, user: CurrentUser, db: DbSession):
    try:
        return account_service.create_transfer(db, user.id, data)
    except account_service.TransferError as error:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(error)) from None
    except account_service.AccountNotFound:
        raise HTTPException(status_code=422, detail="This account does not exist") from None


@router.delete("/transfers/{transfer_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_transfer(transfer_id: int, user: CurrentUser, db: DbSession) -> None:
    transfer = account_service.get_transfer(db, user.id, transfer_id)
    if transfer is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Transfer not found")
    account_service.delete_transfer(db, transfer)
