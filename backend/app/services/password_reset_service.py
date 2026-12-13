""""Forgot password": one-time links that expire."""
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import PasswordResetToken, User
from app.security import hash_password
from app.services.session_service import as_utc, hash_token, revoke_all

MAX_LINKS_PER_HOUR = 3        # stops someone filling a person's inbox with reset emails


def create_link_token(db: Session, user: User, now: datetime) -> str | None:
    """Make a reset token and return it (raw, for the email). None if too many recently."""
    recent = db.scalar(select(func.count(PasswordResetToken.id))
                       .where(PasswordResetToken.user_id == user.id,
                              PasswordResetToken.created_at > now - timedelta(hours=1)))
    if (recent or 0) >= MAX_LINKS_PER_HOUR:
        return None
    raw = secrets.token_urlsafe(32)
    db.add(PasswordResetToken(
        user_id=user.id, token_hash=hash_token(raw), created_at=now,
        expires_at=now + timedelta(minutes=settings.reset_token_minutes),
    ))
    db.commit()
    return raw


def reset_password(db: Session, raw: str, new_password: str, now: datetime) -> bool:
    """Use a link: set the new password and log out every device. False if invalid."""
    token = db.scalar(select(PasswordResetToken)
                      .where(PasswordResetToken.token_hash == hash_token(raw)))
    if token is None or token.used_at is not None or as_utc(token.expires_at) <= now:
        return False
    user = db.get(User, token.user_id)
    if user is None:
        return False
    user.hashed_password = hash_password(new_password)
    # every link for this user stops working, not only this one
    for other in db.scalars(select(PasswordResetToken)
                            .where(PasswordResetToken.user_id == user.id,
                                   PasswordResetToken.used_at.is_(None))):
        other.used_at = now
    revoke_all(db, user, now)          # also commits
    return True


def utc_now() -> datetime:
    return datetime.now(UTC)
