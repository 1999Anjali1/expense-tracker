"""Password hashing (Argon2) and JWT access tokens."""
from datetime import UTC, datetime, timedelta

import jwt
from pwdlib import PasswordHash

from app.config import settings

ALGORITHM = "HS256"
password_hash = PasswordHash.recommended()   # Argon2: slow on purpose, hard to crack


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    return password_hash.verify(password, hashed)


# Checked when the email is unknown, so that answer takes as long as a wrong password and the
# response time does not tell a stranger who has an account.
NOBODY = hash_password("nobody has this password")


def create_access_token(user_id: int, version: int = 0) -> str:
    """A signed token that says 'this is user <id>' and expires after a few minutes.

    `ver` is the user's token_version when the token was made. If the user later logs out
    everywhere (or changes the password) the version goes up and this token stops working.
    """
    expires = datetime.now(UTC) + timedelta(minutes=settings.access_token_expire_minutes)
    payload = {"sub": str(user_id), "ver": version, "exp": expires}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def read_access_token(token: str) -> tuple[int, int] | None:
    """Return (user id, version) from a valid token, or None if it is wrong or expired.
    Tokens made for another purpose (e.g. the 2FA step) are refused."""
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        if payload.get("purpose") is not None:
            return None
        return int(payload["sub"]), int(payload.get("ver", 0))
    except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
        return None
