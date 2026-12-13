"""Login sessions: refresh tokens with rotation, reuse detection and "log out everywhere"."""
import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.config import settings
from app.models import RefreshToken, User

# Two browser tabs may refresh at the same moment with the same cookie. The second one is
# not an attack, so a token replaced in the last few seconds still gives an access token.
GRACE = timedelta(seconds=20)


class InvalidRefreshToken(Exception):
    """The refresh token is unknown, expired, revoked, or was reused."""


def hash_token(raw: str) -> str:
    """Store only a hash: if the database leaks, the tokens in it cannot be used."""
    return hashlib.sha256(raw.encode()).hexdigest()


def as_utc(moment: datetime) -> datetime:
    """SQLite gives back datetimes without a timezone; they are stored in UTC."""
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


def is_active(token: RefreshToken, now: datetime) -> bool:
    return token.revoked_at is None and as_utc(token.expires_at) > now


def _new_token(db: Session, user_id: int, user_agent: str, started: datetime,
               now: datetime) -> tuple[RefreshToken, str]:
    raw = secrets.token_urlsafe(32)                    # 256 random bits
    token = RefreshToken(
        user_id=user_id, token_hash=hash_token(raw), user_agent=user_agent[:200],
        session_started=started, created_at=now,
        expires_at=now + timedelta(days=settings.refresh_token_expire_days),
    )
    db.add(token)
    db.flush()                                         # gives the new row its id
    return token, raw


def start_session(db: Session, user: User, user_agent: str, now: datetime) -> str:
    """After a successful login: create a refresh token and return it (raw, for the cookie)."""
    _, raw = _new_token(db, user.id, user_agent, now, now)
    db.commit()
    return raw


def revoke_all(db: Session, user: User, now: datetime) -> None:
    """End every session of this user and make all their access tokens invalid."""
    db.execute(update(RefreshToken)
               .where(RefreshToken.user_id == user.id, RefreshToken.revoked_at.is_(None))
               .values(revoked_at=now))
    user.token_version += 1
    db.commit()


def rotate(db: Session, raw: str, now: datetime) -> tuple[User, str | None]:
    """Use a refresh token: return the user and a NEW refresh token (the old one is revoked).

    The second value is None inside the grace period: the browser already has the new cookie.
    """
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
    if token is None:
        raise InvalidRefreshToken
    user = db.get(User, token.user_id)
    if user is None:
        raise InvalidRefreshToken

    if token.revoked_at is not None:
        if token.replaced_by_id is None:               # logged out: simply not valid any more
            raise InvalidRefreshToken
        replacement = db.get(RefreshToken, token.replaced_by_id)
        recently = now - as_utc(token.revoked_at) <= GRACE
        if recently and replacement is not None and is_active(replacement, now):
            return user, None                          # two tabs at once: fine
        revoke_all(db, user, now)                      # a ROTATED token came back: assume theft
        raise InvalidRefreshToken

    if as_utc(token.expires_at) <= now:
        raise InvalidRefreshToken

    new_token, new_raw = _new_token(db, user.id, token.user_agent,
                                    as_utc(token.session_started), now)
    token.revoked_at = now
    token.replaced_by_id = new_token.id
    db.commit()
    return user, new_raw


def revoke(db: Session, raw: str, now: datetime) -> None:
    """Log out this browser: its refresh token stops working."""
    token = db.scalar(select(RefreshToken).where(RefreshToken.token_hash == hash_token(raw)))
    if token is not None and token.revoked_at is None:
        token.revoked_at = now
        db.commit()


def list_sessions(db: Session, user_id: int, now: datetime) -> list[RefreshToken]:
    """The sessions that are still active (one current token per logged-in browser)."""
    tokens = db.scalars(select(RefreshToken)
                        .where(RefreshToken.user_id == user_id,
                               RefreshToken.revoked_at.is_(None))
                        .order_by(RefreshToken.created_at.desc()))
    return [token for token in tokens if is_active(token, now)]


def revoke_session(db: Session, user_id: int, session_id: int, now: datetime) -> bool:
    token = db.get(RefreshToken, session_id)
    if token is None or token.user_id != user_id or not is_active(token, now):
        return False
    token.revoked_at = now
    db.commit()
    return True


def purge_old(db: Session, now: datetime) -> int:
    """Delete tokens that expired more than a day ago (run by the background job)."""
    result = db.execute(delete(RefreshToken)
                        .where(RefreshToken.expires_at < now - timedelta(days=1)))
    db.commit()
    return int(getattr(result, "rowcount", 0) or 0)
