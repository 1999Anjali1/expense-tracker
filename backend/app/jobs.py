"""Background job: adds due recurring expenses for every user.

It runs once when the server starts (Render's free plan sleeps when idle, so this catches up
after every wake-up) and then every `recurring_check_hours` hours while the server is running.
"""
import asyncio
import logging
from datetime import UTC, date, datetime

from fastapi.concurrency import run_in_threadpool

from app.database import SessionLocal
from app.services.recurring_service import create_due_expenses
from app.services.session_service import purge_old

logger = logging.getLogger("uvicorn.error")   # shows up in the server log (Render Logs)


def run_recurring_job() -> int:
    with SessionLocal() as db:
        purge_old(db, datetime.now(UTC))      # also tidy up long-expired login tokens
        return create_due_expenses(db, date.today())


async def recurring_loop(every_hours: float) -> None:
    while True:
        try:
            created = await run_in_threadpool(run_recurring_job)   # database work off the loop
            logger.info("Recurring job: %s expense(s) created", created)
        except Exception:                                         # never let the loop die
            logger.exception("Recurring job failed")
        await asyncio.sleep(every_hours * 3600)
