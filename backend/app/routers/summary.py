"""HTTP endpoints for reports and reference data."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from app.dependencies import CurrentUser, DbSession
from app.models import Category
from app.routers.expenses import MONTH_PATTERN
from app.schemas import Summary
from app.services import summary_service

router = APIRouter(prefix="/api", tags=["reports"])


@router.get("/categories", response_model=list[str])
def list_categories():
    """Public: the list of categories (no login needed)."""
    return [category.value for category in Category]


@router.get("/summary", response_model=Summary)
def read_summary(
    user: CurrentUser,
    db: DbSession,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
):
    """The logged-in user's totals for one month (default: this month) and budget status."""
    return summary_service.build_summary(db, user.id, month or date.today().strftime("%Y-%m"))
