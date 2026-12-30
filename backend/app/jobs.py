"""Background job: adds due recurring expenses for every user.

It runs once when the server starts (Render's free plan sleeps when idle, so this catches up
after every wake-up) and then every `recurring_check_hours` hours while the server is running.
"""
import asyncio
import logging
from datetime import UTC, date, datetime

from fastapi.concurrency import run_in_threadpool

from app.config import settings
from app.database import SessionLocal
from app.seed import refresh_demo
from app.services.login_guard import purge_old as purge_old_login_attempts
from app.services.recurring_service import create_due_expenses
from app.services.reminder_service import send_bill_reminders
from app.services.session_service import purge_old

logger = logging.getLogger("uvicorn.error")

LOCAL_APP_URL = "http://localhost:4200"   # used in email links when APP_URL is not set


def run_recurring_job() -> int:
    with SessionLocal() as db:
        purge_old(db, datetime.now(UTC))      # also tidy up long-expired login tokens
        purge_old_login_attempts(db, datetime.now(UTC))
        created = create_due_expenses(db, date.today())
        # links in reminder emails need the site address (APP_URL in production)
        send_bill_reminders(db, date.today(), settings.app_url.rstrip("/") or LOCAL_APP_URL)
        return created


def renew_demo() -> None:
    """A problem with the demo must never stop the app for real users."""
    try:
        with SessionLocal() as db:
            refresh_demo(db, date.today())
    except Exception:
        logger.exception("The demo data could not be renewed")


async def recurring_loop(every_hours: float) -> None:
    while True:
        try:
            created = await run_in_threadpool(run_recurring_job)   # database work off the loop
            logger.info("Recurring job: %s expense(s) created", created)
        except Exception:                                         # never let the loop die
            logger.exception("Recurring job failed")
        await asyncio.sleep(every_hours * 3600)
