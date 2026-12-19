"""Exchange rates, so the form can show what an expense paid abroad is in your currency."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query

from app.dependencies import CurrentUser, DbSession
from app.schemas import Currency, RateRead
from app.services import rate_service

router = APIRouter(prefix="/api/rates", tags=["rates"])


@router.get("", response_model=RateRead)
def read_rate(
    base: Currency,
    user: CurrentUser,
    db: DbSession,
    quote: Currency | None = None,
    day: Annotated[date | None, Query(description="Default: today")] = None,
):
    """1 `base` = rate `quote` on `day` (quote defaults to your own currency)."""
    target = quote or user.currency
    when = min(day or date.today(), date.today())
    try:
        rate = rate_service.get_rate(db, base, target, when)
    except rate_service.RateUnavailable as error:
        raise HTTPException(status_code=503, detail=str(error)) from None
    return RateRead(base=base, quote=target, day=when, rate=rate)
