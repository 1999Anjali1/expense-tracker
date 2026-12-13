"""Two-factor login with an authenticator app (TOTP, RFC 6238) and one-time backup codes.

- The TOTP secret is encrypted with a key derived from SECRET_KEY before it is stored.
- A code is accepted for its 30-second step (plus one step either side, for clock drift),
  and each step can be used only ONCE, so an overheard code cannot be replayed.
- Backup codes are random, shown once, and stored only as keyed hashes (HMAC-SHA256).
"""
import base64
import hashlib
import hmac
import io
import secrets
from datetime import UTC, datetime, timedelta

import jwt
import pyotp
import segno
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import BackupCode, User
from app.security import ALGORITHM

ISSUER = "Smart Expense Tracker"
BACKUP_CODE_COUNT = 10
CHALLENGE_MINUTES = 5


# ---------- Encrypting the secret ----------
def _fernet() -> Fernet:
    key = hashlib.sha256(f"totp:{settings.secret_key}".encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def decrypt(token: str) -> str | None:
    try:
        return _fernet().decrypt(token.encode()).decode()
    except InvalidToken:
        return None


# ---------- Codes ----------
def normalise(code: str) -> str:
    """'123 456' -> '123456', 'abcd-efgh' -> 'ABCDEFGH'."""
    return "".join(ch for ch in code.upper() if ch.isalnum())


def matching_step(secret: str, code: str, now: datetime, last_step: int | None) -> int | None:
    """The 30-second step the code belongs to, or None if wrong or already used."""
    totp = pyotp.TOTP(secret)
    code = normalise(code)
    if len(code) != 6 or not code.isdigit():
        return None
    for offset in (0, -1, 1):                      # allow a little clock difference
        moment = now + timedelta(seconds=30 * offset)
        if hmac.compare_digest(totp.at(moment), code):
            step = totp.timecode(moment)
            if last_step is not None and step <= last_step:
                return None                        # this code (or an older one) was used
            return step
    return None


def _hash_backup(code: str) -> str:
    return hmac.new(settings.secret_key.encode(), normalise(code).encode(),
                    hashlib.sha256).hexdigest()


def new_backup_codes(db: Session, user: User) -> list[str]:
    """Replace the user's backup codes with 10 new ones (shown once)."""
    db.execute(delete(BackupCode).where(BackupCode.user_id == user.id))
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"     # no 0/O or 1/I to mix up
    codes = []
    for _ in range(BACKUP_CODE_COUNT):
        raw = "".join(secrets.choice(alphabet) for _ in range(10))
        codes.append(f"{raw[:5]}-{raw[5:]}")
        db.add(BackupCode(user_id=user.id, code_hash=_hash_backup(raw)))
    db.commit()
    return codes


def use_backup_code(db: Session, user: User, code: str, now: datetime) -> bool:
    row = db.scalar(select(BackupCode).where(BackupCode.user_id == user.id,
                                             BackupCode.code_hash == _hash_backup(code),
                                             BackupCode.used_at.is_(None)))
    if row is None:
        return False
    row.used_at = now
    db.commit()
    return True


def backup_codes_left(db: Session, user_id: int) -> int:
    return len(db.scalars(select(BackupCode.id).where(BackupCode.user_id == user_id,
                                                      BackupCode.used_at.is_(None))).all())


def verify(db: Session, user: User, code: str, now: datetime) -> bool:
    """An authenticator code OR an unused backup code."""
    secret = decrypt(user.totp_secret) if user.totp_secret else None
    if secret is not None:
        step = matching_step(secret, code, now, user.totp_last_step)
        if step is not None:
            user.totp_last_step = step
            db.commit()
            return True
    return use_backup_code(db, user, code, now)


# ---------- Turning it on and off ----------
def start_setup(db: Session, user: User) -> tuple[str, str, str]:
    """A new secret (not active until confirmed with a code). Returns secret, URI, QR."""
    secret = pyotp.random_base32()
    user.totp_secret = encrypt(secret)
    user.totp_last_step = None
    db.commit()
    uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=ISSUER)
    buffer = io.BytesIO()
    segno.make(uri, error="m").save(buffer, kind="png", scale=5, border=2)
    qr = "data:image/png;base64," + base64.b64encode(buffer.getvalue()).decode()
    return secret, uri, qr


def confirm_setup(db: Session, user: User, code: str, now: datetime) -> list[str] | None:
    """Check the first code from the app; if right, 2FA is on. Returns the backup codes."""
    secret = decrypt(user.totp_secret) if user.totp_secret else None
    if secret is None:
        return None
    step = matching_step(secret, code, now, None)
    if step is None:
        return None
    user.totp_enabled, user.totp_last_step = True, step
    db.commit()
    return new_backup_codes(db, user)


def disable(db: Session, user: User) -> None:
    user.totp_enabled, user.totp_secret, user.totp_last_step = False, None, None
    db.execute(delete(BackupCode).where(BackupCode.user_id == user.id))
    db.commit()


# ---------- The second login step ----------
def make_challenge(user: User) -> str:
    """A short-lived token that says 'the password was right for this user'."""
    payload = {"sub": str(user.id), "ver": user.token_version, "purpose": "2fa",
               "exp": datetime.now(UTC) + timedelta(minutes=CHALLENGE_MINUTES)}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM)


def read_challenge(token: str) -> tuple[int, int] | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        if payload.get("purpose") != "2fa":
            return None
        return int(payload["sub"]), int(payload.get("ver", 0))
    except (jwt.InvalidTokenError, KeyError, ValueError, TypeError):
        return None
