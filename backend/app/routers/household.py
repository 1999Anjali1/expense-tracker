"""HTTP endpoints for the shared household. Every endpoint needs a logged-in user."""
from collections.abc import Callable
from html import escape
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, HTTPException, Query, Request, status

from app.config import settings
from app.dependencies import CurrentUser, DbSession
from app.email import Email, SendLimit, is_set_up, page, send_safely
from app.routers.auth import site_url
from app.routers.expenses import MONTH_PATTERN
from app.schemas import (
    HouseholdIn,
    HouseholdView,
    InviteCreated,
    InviteIn,
    InvitePreview,
    JoinIn,
    SettlementIn,
    SettlementRead,
    SharedExpenseIn,
    SharedExpenseRead,
)
from app.services import household_service as service
from app.services.household_service import HouseholdError
from app.services.session_service import as_utc

router = APIRouter(prefix="/api/household", tags=["household"])


def run[T](action: Callable[[], T]) -> T:
    """Turn a broken household rule into the right HTTP answer (403, 404, 409...)."""
    try:
        return action()
    except HouseholdError as error:
        raise HTTPException(status_code=error.status, detail=error.message) from None


@router.get("", response_model=HouseholdView | None)
def read_household(user: CurrentUser, db: DbSession):
    """Your household with members, balances and who should pay whom. null = none yet."""
    return service.view(db, user.id, service.now())


@router.post("", response_model=HouseholdView, status_code=status.HTTP_201_CREATED)
def create_household(data: HouseholdIn, user: CurrentUser, db: DbSession):
    run(lambda: service.create(db, user.id, data.name))
    return service.view(db, user.id, service.now())


@router.put("", response_model=HouseholdView)
def rename_household(data: HouseholdIn, user: CurrentUser, db: DbSession):
    run(lambda: service.rename(db, user.id, data.name))
    return service.view(db, user.id, service.now())


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_household(user: CurrentUser, db: DbSession) -> None:
    """Owner only: deletes the household and all its shared expenses and payments."""
    run(lambda: service.delete_household(db, user.id))


@router.post("/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_household(user: CurrentUser, db: DbSession) -> None:
    run(lambda: service.leave(db, user.id))


@router.delete("/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_member(user_id: int, user: CurrentUser, db: DbSession) -> None:
    run(lambda: service.remove_member(db, user.id, user_id))


@router.post("/members/{user_id}/make-owner", status_code=status.HTTP_204_NO_CONTENT)
def make_owner(user_id: int, user: CurrentUser, db: DbSession) -> None:
    run(lambda: service.make_owner(db, user.id, user_id))


# ---------- Invites ----------
def invite_email(to: str, inviter: str, household: str, link: str) -> Email:
    lines = [f"{inviter} invited you to share costs in \"{household}\" on Smart Expense Tracker.",
             f"The link works for {service.INVITE_DAYS} days, for this email address only."]
    return Email(to=to, subject=f"Join \"{household}\" on Smart Expense Tracker",
                 text="\n\n".join([lines[0], link, lines[1]]),
                 html=page("You're invited", [escape(line) for line in lines],
                           ("Join the household", link)))


invite_emails = SendLimit(most=20, seconds=24 * 3600)


@router.post("/invites", response_model=InviteCreated, status_code=status.HTTP_201_CREATED)
def create_invite(data: InviteIn, request: Request, background: BackgroundTasks,
                  user: CurrentUser, db: DbSession):
    """Owner only. Emails a one-time link, and returns it so it can also be shared by hand.
    The demo makes the link but sends no email: anybody can use the demo."""
    demo = user.email in settings.demo_emails
    if not demo and not invite_emails.allow(user.id):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail="Too many invites today. Try again tomorrow.")
    row, raw = run(lambda: service.invite(db, user.id, data.email, service.now()))
    link = f"{site_url(request)}/household/join?token={raw}"
    view = service.view(db, user.id, service.now())
    if not demo:
        background.add_task(send_safely, invite_email(row.email, user.email,
                                                      view.name if view else "", link))
    return InviteCreated(id=row.id, email=row.email, expires_at=as_utc(row.expires_at), link=link,
                         emailed=is_set_up() and not demo)


@router.delete("/invites/{invite_id}", status_code=status.HTTP_204_NO_CONTENT)
def cancel_invite(invite_id: int, user: CurrentUser, db: DbSession) -> None:
    run(lambda: service.cancel_invite(db, user.id, invite_id))


@router.get("/invites/preview", response_model=InvitePreview)
def preview_invite(token: Annotated[str, Query(min_length=10, max_length=200)],
                   user: CurrentUser, db: DbSession):
    row, name = run(lambda: service.preview_invite(db, token, service.now()))
    return InvitePreview(household_name=name, invited_email=row.email,
                         expires_at=as_utc(row.expires_at))


@router.post("/join", response_model=HouseholdView)
def join_household(data: JoinIn, user: CurrentUser, db: DbSession):
    run(lambda: service.join(db, user, data.token, service.now()))
    return service.view(db, user.id, service.now())


# ---------- Shared expenses ----------
@router.get("/expenses", response_model=list[SharedExpenseRead])
def list_shared_expenses(user: CurrentUser, db: DbSession,
                         month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None):
    return run(lambda: service.list_expenses(db, user.id, month or service.today_month()))


@router.post("/expenses", response_model=SharedExpenseRead, status_code=status.HTTP_201_CREATED)
def add_shared_expense(data: SharedExpenseIn, user: CurrentUser, db: DbSession):
    return run(lambda: service.add_expense(db, user.id, data))


@router.put("/expenses/{expense_id}", response_model=SharedExpenseRead)
def update_shared_expense(expense_id: int, data: SharedExpenseIn, user: CurrentUser,
                          db: DbSession):
    return run(lambda: service.update_expense(db, user.id, expense_id, data))


@router.delete("/expenses/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_shared_expense(expense_id: int, user: CurrentUser, db: DbSession) -> None:
    run(lambda: service.delete_expense(db, user.id, expense_id))


# ---------- Settling up ----------
@router.get("/settlements", response_model=list[SettlementRead])
def list_settlements(user: CurrentUser, db: DbSession):
    return run(lambda: service.list_settlements(db, user.id))


@router.post("/settlements", response_model=SettlementRead, status_code=status.HTTP_201_CREATED)
def record_payment(data: SettlementIn, user: CurrentUser, db: DbSession):
    """Record that you paid another member (e.g. after 'Who pays whom')."""
    return run(lambda: service.settle(db, user.id, data))


@router.delete("/settlements/{settlement_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_payment(settlement_id: int, user: CurrentUser, db: DbSession) -> None:
    run(lambda: service.delete_settlement(db, user.id, settlement_id))
