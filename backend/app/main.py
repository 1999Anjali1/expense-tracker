"""Creates the FastAPI application and connects all the parts.

The database tables are created and changed by Alembic migrations:
    alembic upgrade head
"""
import asyncio
import contextlib
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app import observability
from app.config import settings
from app.dependencies import DbSession
from app.frontend import STATIC_DIR, SinglePageApp
from app.jobs import recurring_loop, renew_demo
from app.routers import (
    accounts,
    auth,
    backup,
    budget,
    categories,
    category_budgets,
    expenses,
    goals,
    household,
    imports,
    income,
    loans,
    rates,
    receipts,
    recurring,
    reports,
    sms,
    splits,
    subscriptions,
    summary,
    tags,
)
from app.security_headers import SecurityHeadersMiddleware


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Before the first request: check the settings and renew the demo. While the server runs:
    the recurring-expense job."""
    settings.check_for_production()
    await run_in_threadpool(renew_demo)
    task = None
    if settings.recurring_check_hours > 0:
        task = asyncio.create_task(recurring_loop(settings.recurring_check_hours))
    yield
    if task is not None:
        task.cancel()
        with contextlib.suppress(asyncio.CancelledError):
            await task


observability.configure_logging()
observability.init_sentry()

app = FastAPI(title=settings.app_name, version="2.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID"],
)
app.add_middleware(SecurityHeadersMiddleware, index=STATIC_DIR / "index.html")
observability.install(app)      # added last = runs first: every request gets an ID

app.include_router(auth.router)
app.include_router(backup.router)
app.include_router(splits.router)       # before expenses: /api/expenses/splits/...
app.include_router(expenses.router)
app.include_router(receipts.router)
app.include_router(rates.router)
app.include_router(accounts.router)
app.include_router(income.router)
app.include_router(loans.router)
app.include_router(goals.router)
app.include_router(household.router)
app.include_router(imports.router)
app.include_router(subscriptions.router)   # before recurring: /api/recurring/suggestions
app.include_router(recurring.router)
app.include_router(budget.router)
app.include_router(categories.router)
app.include_router(category_budgets.router)
app.include_router(summary.router)
app.include_router(tags.router)
app.include_router(reports.router)
app.include_router(sms.router)


@app.get("/api/health", tags=["health"])
def health() -> dict[str, str]:
    """Is the app running? (Used by Docker and Render.) Also shows which version."""
    return {"status": "ok", "version": settings.release[:7] or "dev"}


@app.get("/api/health/ready", tags=["health"])
def ready(db: DbSession) -> JSONResponse:
    """Can the app do real work? Checks that the database answers."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        observability.logger.exception("Readiness check: the database did not answer")
        return JSONResponse(status_code=503, content={"status": "unavailable",
                                                      "database": "down"})
    return JSONResponse(content={"status": "ready", "database": "ok"})


# In production the Angular app is served from here too (mounted last, after the API)
if STATIC_DIR.is_dir():
    app.mount("/", SinglePageApp(directory=STATIC_DIR, html=True), name="frontend")
