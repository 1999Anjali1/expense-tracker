"""HTTP endpoints for the Reports page. Every endpoint needs a logged-in user."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse

from app.dependencies import CurrentUser, DbSession
from app.routers.expenses import MONTH_PATTERN
from app.schemas import CalendarMonth, MonthComparison, YearReport
from app.services import calendar_service, report_service

router = APIRouter(prefix="/api/reports", tags=["reports"])


@router.get("/year", response_model=YearReport)
def read_year(
    user: CurrentUser,
    db: DbSession,
    year: Annotated[int | None, Query(ge=2000, le=2100)] = None,
):
    """Spent, income and savings for every month of one year (default: this year)."""
    return report_service.year_report(db, user.id, year or date.today().year)


@router.get("/compare", response_model=MonthComparison)
def compare(
    user: CurrentUser,
    db: DbSession,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
):
    """This month vs the month before, per category (default: this month)."""
    return report_service.compare_months(db, user.id, month or date.today().strftime("%Y-%m"))


@router.get("/calendar", response_model=CalendarMonth)
def calendar(
    user: CurrentUser,
    db: DbSession,
    month: Annotated[str | None, Query(pattern=MONTH_PATTERN)] = None,
):
    """Every day of one month: spent, number of expenses, income; plus the bills to come."""
    return calendar_service.month_calendar(db, user.id, month or date.today().strftime("%Y-%m"))


@router.get("/expenses.csv", response_class=StreamingResponse)
def export_csv(user: CurrentUser, db: DbSession, date_from: date, date_to: date):
    """Download expenses between two dates (both included) as a CSV file for Excel."""
    if date_from > date_to:
        raise HTTPException(status_code=422,
                            detail="date_from must be on or before date_to")
    if (date_to - date_from).days > 366 * 5:
        raise HTTPException(status_code=422,
                            detail="Export at most 5 years at a time")
    filename = f"expenses_{date_from}_to_{date_to}.csv"
    expenses = report_service.expenses_between(db, user.id, date_from, date_to)
    return StreamingResponse(
        report_service.csv_lines(expenses),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
