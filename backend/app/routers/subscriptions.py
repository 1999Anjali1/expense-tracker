"""HTTP endpoints for the subscription finder (suggested recurring expenses)."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from app.dependencies import CurrentUser, DbSession
from app.schemas import RecurringRead, SubscriptionSuggestion
from app.services import subscription_service

router = APIRouter(prefix="/api/recurring/suggestions", tags=["recurring"])

SuggestionKey = Annotated[str, Path(pattern=r"^[0-9a-f]{16}$")]


@router.get("", response_model=list[SubscriptionSuggestion])
def list_suggestions(user: CurrentUser, db: DbSession):
    """Payments that came back every month and could become recurring expenses."""
    return subscription_service.find(db, user.id, date.today())


@router.post("/{key}/accept", response_model=RecurringRead, status_code=status.HTTP_201_CREATED)
def accept_suggestion(key: SuggestionKey, user: CurrentUser, db: DbSession):
    """Make it a recurring expense, starting at the next payment."""
    found = {s.key: s for s in subscription_service.find(db, user.id, date.today())}
    if key not in found:
        raise HTTPException(status_code=404, detail="Suggestion not found")
    return subscription_service.accept(db, user.id, found[key])


@router.post("/{key}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
def dismiss_suggestion(key: SuggestionKey, user: CurrentUser, db: DbSession) -> None:
    """"Not a subscription": stop suggesting it."""
    subscription_service.dismiss(db, user.id, key)
