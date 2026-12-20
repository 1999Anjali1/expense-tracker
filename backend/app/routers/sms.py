"""HTTP endpoints for bank SMS.

- POST /api/sms/inbox: the PHONE sends each bank SMS here, with the personal key in the
  X-SMS-Key header (no login: phone automations cannot log in). JSON {"text": "..."} or the
  plain text of the SMS.
- Everything else is for the app (logged in): link a phone, paste an SMS, see the list,
  remove a wrong one, add one that is waiting.
"""
import json
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from pydantic import ValidationError

from app.config import settings
from app.dependencies import CurrentUser, DbSession
from app.models import SmsMessage, User
from app.routers.auth import refuse_for_demo
from app.routers.categories import check_categories
from app.schemas import (
    SmsAdd,
    SmsLinkCreated,
    SmsLinkStatus,
    SmsList,
    SmsMessageRead,
    SmsResult,
    SmsStatus,
    SmsText,
)
from app.services import sms_service

router = APIRouter(prefix="/api/sms", tags=["bank sms"])
MAX_BODY = 4000   # bytes; an SMS is far shorter


def _result(message: SmsMessage, duplicate: bool) -> SmsResult:
    return SmsResult(id=message.id, status=message.status, reason=message.reason,  # type: ignore[arg-type]
                     duplicate=duplicate, amount=message.amount, currency=message.currency,
                     merchant=message.merchant, expense_id=message.expense_id)


def _receive(db: DbSession, user: User, sms: SmsText) -> SmsResult:
    try:
        message, duplicate = sms_service.receive(db, user, sms.text, sms.sender, sms_service.now())
    except sms_service.TooManyMessages:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail="Too many SMS today. Check the phone automation.") from None
    return _result(message, duplicate)


# ---------- From the phone ----------

@router.post("/inbox", response_model=SmsResult)
async def inbox(request: Request, db: DbSession,
                x_sms_key: Annotated[str | None, Header()] = None,
                sender: Annotated[str | None, Query(max_length=40)] = None):
    """Receive one bank SMS from the phone automation."""
    user = sms_service.user_for_key(db, x_sms_key, sms_service.now()) if x_sms_key else None
    if user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="Unknown SMS key. Make a new one in the app (Bank SMS page).")
    body = await request.body()
    if len(body) > MAX_BODY:
        raise HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                            detail="Too long for an SMS")
    try:
        if "json" in request.headers.get("content-type", ""):
            sms = SmsText.model_validate(json.loads(body))
        else:   # plain text: what most automation apps send most easily
            sms = SmsText(text=body.decode("utf-8", errors="replace"), sender=sender)
    except (ValueError, ValidationError):
        raise HTTPException(status_code=422,
                            detail='Send the SMS as {"text": "..."} or as plain text') from None
    if sms.sender is None:
        sms.sender = sender
    return _receive(db, user, sms)


# ---------- In the app ----------

@router.get("/link", response_model=SmsLinkStatus)
def link_status(user: CurrentUser, db: DbSession):
    link = sms_service.get_link(db, user.id)
    if link is None:
        return SmsLinkStatus(enabled=False)
    return SmsLinkStatus(enabled=True, created_at=link.created_at, last_used_at=link.last_used_at)


@router.post("/link", response_model=SmsLinkCreated, status_code=status.HTTP_201_CREATED)
def create_link(request: Request, user: CurrentUser, db: DbSession):
    """A new personal key for the phone (shown once). An older key stops working."""
    refuse_for_demo(user)
    key = sms_service.create_link(db, user.id, sms_service.now())
    base = settings.app_url.rstrip("/") or str(request.base_url).rstrip("/")
    return SmsLinkCreated(key=key, inbox_url=f"{base}/api/sms/inbox")


@router.delete("/link", status_code=status.HTTP_204_NO_CONTENT)
def delete_link(user: CurrentUser, db: DbSession) -> None:
    """Unlink the phone: its key stops working at once."""
    sms_service.delete_link(db, user.id)


@router.post("/paste", response_model=SmsResult)
def paste(sms: SmsText, user: CurrentUser, db: DbSession):
    """Paste a bank SMS by hand: the same as the phone sending it."""
    return _receive(db, user, sms)


@router.get("/messages", response_model=SmsList)
def list_messages(user: CurrentUser, db: DbSession,
                  status_filter: Annotated[SmsStatus | None, Query(alias="status")] = None):
    messages = sms_service.list_messages(db, user.id, status_filter)
    return SmsList(messages=[sms_service.to_read(db, m) for m in messages],
                   counts=sms_service.counts(db, user.id))


def get_message_or_404(message_id: int, user: CurrentUser, db: DbSession) -> SmsMessage:
    message = sms_service.get_message(db, user.id, message_id)
    if message is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="SMS not found")
    return message


FoundMessage = Annotated[SmsMessage, Depends(get_message_or_404)]


@router.post("/messages/{message_id}/remove", response_model=SmsMessageRead)
def remove(message: FoundMessage, db: DbSession):
    """Spam or wrong: removes the expense (or refund) this SMS made."""
    sms_service.remove(db, message)
    return sms_service.to_read(db, message)


@router.post("/messages/{message_id}/add", response_model=SmsMessageRead)
def add(data: SmsAdd, message: FoundMessage, user: CurrentUser, db: DbSession):
    """Add an SMS that was not added by itself (withdrawal, unclear, ignored, removed)."""
    if data.category:
        check_categories(db, user.id, data.category)
    sms_service.add(db, user, message, data.category, data.description)
    if message.status != "added":
        raise HTTPException(status_code=422, detail=message.reason or "Could not add this SMS")
    return sms_service.to_read(db, message)


@router.put("/messages/{message_id}/expense", response_model=SmsMessageRead)
def update_expense(data: SmsAdd, message: FoundMessage, user: CurrentUser, db: DbSession):
    """Change the reason (description) or category of the expense made from this SMS.
    A new category is remembered for that shop."""
    if data.category:
        check_categories(db, user.id, data.category)
    if not sms_service.update_expense(db, message, data.category, data.description):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="This SMS has no expense (add it first)")
    return sms_service.to_read(db, message)
