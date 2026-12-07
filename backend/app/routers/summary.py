"""HTTP endpoints for reports and reference data."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category
from app.routers.expenses import MONTH_PATTERN
from app.schemas import Summary
from app.services import summary_service

router = APIRouter(prefix="/api", tags=["reports"])

DbSession = Annotated[Session, Depends(get_db)]


@router.get("/categories", response_model=list[str])
def list_categories():
    return [category.value for category in Category]


@router.get("/summary", response_model=Summary)
def read_summary(
    db: DbSession,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
):
    """Totals for one month (default: this month), month-by-month totals and budget status."""
    return summary_service.build_summary(db, month or date.today().strftime("%Y-%m"))
