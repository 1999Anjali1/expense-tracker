"""Slow down password guessing: too many failed logins -> wait a while (HTTP 429).

Two limits, both counted in a sliding window (default 15 minutes):
- per email: protects one account from someone guessing its password;
- per IP address: stops one machine trying a common password on many accounts.
Failed attempts are stored in the database, so they survive restarts and Render's sleep.
"""
import math
from datetime import datetime, timedelta

from fastapi import Request
from sqlalchemy import ColumnElement, delete, func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import LoginAttempt
from app.services.session_service import as_utc


def client_ip(request: Request) -> str | None:
    """The visitor's IP address, or None if it cannot be known safely.

    Proxies APPEND to X-Forwarded-For, and a client can send a fake value first, so only
    the entries added by our own proxies (the last `trusted_proxy_hops`) can be believed.
    """
    forwarded = request.headers.get("x-forwarded-for")
    hops = settings.trusted_proxy_hops
    if hops > 0 and forwarded:
        entries = [part.strip() for part in forwarded.split(",") if part.strip()]
        if len(entries) >= hops:
            return entries[-hops][:64]
        return None
    if forwarded:            # behind a proxy we were not told to trust: don't guess
        return None
    return request.client.host if request.client else None


def _seconds_to_wait(db: Session, condition: ColumnElement[bool], limit: int,
                     now: datetime) -> int:
    window = timedelta(minutes=settings.login_window_minutes)
    count, oldest = db.execute(
        select(func.count(LoginAttempt.id), func.min(LoginAttempt.created_at))
        .where(condition, LoginAttempt.created_at > now - window)
    ).one()
    if count < limit or oldest is None:
        return 0
    return max(1, math.ceil((as_utc(oldest) + window - now).total_seconds()))


def seconds_to_wait(db: Session, email: str, ip: str | None, now: datetime) -> int:
    """0 = go ahead; otherwise how long this email / address must wait."""
    wait = _seconds_to_wait(db, LoginAttempt.email == email,
                            settings.login_max_failures_per_email, now)
    if ip is not None:
        wait = max(wait, _seconds_to_wait(db, LoginAttempt.ip == ip,
                                          settings.login_max_failures_per_ip, now))
    return wait


def record_failure(db: Session, email: str, ip: str | None, now: datetime) -> None:
    db.add(LoginAttempt(email=email, ip=ip, created_at=now))
    db.commit()


def clear(db: Session, email: str) -> None:
    """After a successful login the account's failed attempts no longer count."""
    db.execute(delete(LoginAttempt).where(LoginAttempt.email == email))
    db.commit()


def purge_old(db: Session, now: datetime) -> int:
    """Run by the background job: forget attempts older than a day."""
    result = db.execute(delete(LoginAttempt).where(LoginAttempt.created_at < now
                                                   - timedelta(days=1)))
    db.commit()
    return int(getattr(result, "rowcount", 0) or 0)


def wait_message(seconds: int) -> str:
    minutes = math.ceil(seconds / 60)
    return (f"Too many failed attempts. Try again in {minutes} minute"
            f"{'' if minutes == 1 else 's'}.")
