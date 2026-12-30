"""Register, log in and out, refresh the session, and the account settings.

How login works:
- POST /login returns a short-lived ACCESS token in the JSON body (the app keeps it in memory
  and sends it as "Authorization: Bearer ...") and sets a REFRESH token as an httpOnly cookie.
- When the access token expires, POST /refresh uses the cookie to get a new one. The refresh
  token is replaced every time (rotation). JavaScript can never read the cookie.
"""
from datetime import UTC, datetime
from typing import Annotated

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Cookie,
    Depends,
    HTTPException,
    Request,
    Response,
    status,
)
from fastapi.security import OAuth2PasswordRequestForm

from app.config import settings
from app.dependencies import CurrentUser, DbSession
from app.email import Email, EmailError, SendLimit, is_set_up, page, send_email, send_safely
from app.models import User
from app.schemas import (
    CURRENCIES,
    AccountDelete,
    BackupCodes,
    ForgotPassword,
    PasswordChange,
    ResetPassword,
    SessionRead,
    SettingsUpdate,
    Token,
    TwoFactorChallenge,
    TwoFactorCode,
    TwoFactorDisable,
    TwoFactorLogin,
    TwoFactorSetup,
    UserCreate,
    UserRead,
)
from app.security import create_access_token, verify_password
from app.services import (
    login_guard,
    password_reset_service,
    session_service,
    two_factor_service,
    user_service,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

REFRESH_COOKIE = "refresh_token"
COOKIE_PATH = "/api/auth"              # the browser sends the cookie ONLY to these endpoints
LOCAL_HOSTS = {"localhost", "127.0.0.1"}

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def now() -> datetime:
    return datetime.now(UTC)


def refuse_for_demo(user: User) -> None:
    """The demo logins are shared by everyone who tries the app: nobody may lock them."""
    if user.email in settings.demo_emails:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN,
                            detail="Not allowed on the demo account. Register your own to try it.")


def access_token_for(user: User) -> Token:
    return Token(access_token=create_access_token(user.id, user.token_version),
                 expires_in=settings.access_token_expire_minutes * 60)


def set_refresh_cookie(response: Response, request: Request, raw: str) -> None:
    response.set_cookie(
        REFRESH_COOKIE, raw,
        max_age=settings.refresh_token_expire_days * 24 * 3600,
        path=COOKIE_PATH,
        httponly=True,                                        # JavaScript cannot read it
        secure=request.url.hostname not in LOCAL_HOSTS,       # HTTPS only (except local dev)
        samesite="strict",                                    # never sent by other websites
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(REFRESH_COOKIE, path=COOKIE_PATH)


def new_session(response: Response, request: Request, db: DbSession, user: User) -> Token:
    raw = session_service.start_session(db, user, request.headers.get("user-agent", ""), now())
    set_refresh_cookie(response, request, raw)
    return access_token_for(user)


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, db: DbSession):
    if user_service.get_user_by_email(db, data.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="An account with this email already exists")
    return user_service.create_user(db, data)


@router.post("/login", response_model=Token | TwoFactorChallenge)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], request: Request,
          response: Response, db: DbSession):
    """Log in with email (in the 'username' field) and password.

    After too many wrong passwords the answer is 429 (with Retry-After) for a while, even
    for the right password, so guessing gets very slow. Unknown emails count the same way,
    so the answer never reveals whether an account exists.
    """
    email, ip, moment = form.username.strip().lower(), login_guard.client_ip(request), now()
    wait = login_guard.seconds_to_wait(db, email, ip, moment)
    if wait:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail=login_guard.wait_message(wait),
                            headers={"Retry-After": str(wait)})
    user = user_service.authenticate(db, email, form.password)
    if user is None:
        login_guard.record_failure(db, email, ip, moment)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Wrong email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    login_guard.clear(db, email)
    if user.totp_enabled:            # the password was right; now the code from the phone
        return TwoFactorChallenge(challenge=two_factor_service.make_challenge(user))
    return new_session(response, request, db, user)


@router.post("/login/2fa", response_model=Token)
def login_second_step(data: TwoFactorLogin, request: Request, response: Response,
                      db: DbSession):
    """Finish logging in with the 6-digit code (or a backup code). Wrong codes count
    towards the same limit as wrong passwords."""
    expired = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="The login took too long. Please start again.")
    claims = two_factor_service.read_challenge(data.challenge)
    if claims is None:
        raise expired
    user = db.get(User, claims[0])
    if user is None or user.token_version != claims[1] or not user.totp_enabled:
        raise expired
    ip, moment = login_guard.client_ip(request), now()
    wait = login_guard.seconds_to_wait(db, user.email, ip, moment)
    if wait:
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail=login_guard.wait_message(wait),
                            headers={"Retry-After": str(wait)})
    if not two_factor_service.verify(db, user, data.code, moment):
        login_guard.record_failure(db, user.email, ip, moment)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="That code is not right. Try the newest code in the app.")
    login_guard.clear(db, user.email)
    return new_session(response, request, db, user)


@router.post("/refresh", response_model=Token)
def refresh(request: Request, response: Response, db: DbSession,
            refresh_token: RefreshCookie = None):
    """Swap the refresh cookie for a new access token (and a new refresh cookie)."""
    expired = HTTPException(status_code=status.HTTP_401_UNAUTHORIZED,
                            detail="The session has expired. Please log in again.")
    if not refresh_token:
        raise expired
    try:
        user, new_raw = session_service.rotate(db, refresh_token, now())
    except session_service.InvalidRefreshToken:
        clear_refresh_cookie(response)
        raise expired from None
    if new_raw is not None:
        set_refresh_cookie(response, request, new_raw)
    return access_token_for(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response, db: DbSession, refresh_token: RefreshCookie = None) -> None:
    """Log out this browser. Works even when the access token has already expired."""
    if refresh_token:
        session_service.revoke(db, refresh_token, now())
    clear_refresh_cookie(response)


@router.post("/logout-all", status_code=status.HTTP_204_NO_CONTENT)
def logout_everywhere(response: Response, user: CurrentUser, db: DbSession) -> None:
    """End every session on every device, including this one."""
    session_service.revoke_all(db, user, now())
    clear_refresh_cookie(response)


@router.get("/sessions", response_model=list[SessionRead])
def list_sessions(user: CurrentUser, db: DbSession, refresh_token: RefreshCookie = None):
    current_hash = session_service.hash_token(refresh_token) if refresh_token else None
    return [
        SessionRead(id=token.id, user_agent=token.user_agent,
                    session_started=session_service.as_utc(token.session_started),
                    last_active=session_service.as_utc(token.created_at),
                    current=token.token_hash == current_hash)
        for token in session_service.list_sessions(db, user.id, now())
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def end_session(session_id: int, user: CurrentUser, db: DbSession) -> None:
    """Log out one other device. (Its current access token runs out within minutes.)"""
    if not session_service.revoke_session(db, user.id, session_id, now()):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")


@router.get("/me", response_model=UserRead)
def read_me(user: CurrentUser):
    return user


@router.get("/currencies", response_model=list[str])
def list_currencies():
    """Public: the currencies a user can choose for showing amounts."""
    return list(CURRENCIES)


@router.patch("/me", response_model=UserRead)
def update_settings(data: SettingsUpdate, user: CurrentUser, db: DbSession):
    return user_service.update_settings(db, user, data.currency, data.bill_reminders)


@router.put("/me/password", response_model=Token)
def change_password(data: PasswordChange, request: Request, response: Response,
                    user: CurrentUser, db: DbSession):
    """Change the password. Every OTHER device is logged out; this one gets a fresh session."""
    refuse_for_demo(user)
    if data.new_password == data.current_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The new password must be different from the current one")
    if not user_service.change_password(db, user, data.current_password, data.new_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The current password is wrong")
    session_service.revoke_all(db, user, now())
    return new_session(response, request, db, user)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(data: AccountDelete, response: Response, user: CurrentUser,
                   db: DbSession) -> None:
    """Permanently delete the account and all its data. The password must be given again."""
    refuse_for_demo(user)
    if not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The password is wrong")
    user_service.delete_account(db, user)
    clear_refresh_cookie(response)


def site_url(request: Request) -> str:
    """Where links in emails point to: APP_URL, or the address this request came to."""
    if settings.app_url:
        return settings.app_url.rstrip("/")
    host = request.headers.get("host", "localhost")
    scheme = "http" if request.url.hostname in LOCAL_HOSTS else "https"
    return f"{scheme}://{host}"


def reset_email(to: str, link: str) -> Email:
    minutes = settings.reset_token_minutes
    lines = ["Someone (hopefully you) asked to reset the password for this account.",
             f"The link works once and expires in {minutes} minutes.",
             "If it was not you, ignore this email. Your password stays the same."]
    return Email(to=to, subject="Reset your password",
                 text="\n\n".join([lines[0], link, *lines[1:]]),
                 html=page("Reset your password", lines, ("Choose a new password", link)))


@router.post("/forgot-password", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(data: ForgotPassword, request: Request, background: BackgroundTasks,
                    db: DbSession) -> dict[str, str]:
    """Always the same answer, so nobody can find out which emails have an account.
    The email is sent in the background, so the answer is equally fast either way."""
    user = user_service.get_user_by_email(db, data.email)
    if user is not None:
        raw = password_reset_service.create_link_token(db, user, now())
        if raw is not None:
            link = f"{site_url(request)}/reset-password?token={raw}"
            background.add_task(send_safely, reset_email(user.email, link))
    return {"detail": "If an account exists for this email, a reset link is on its way."}


@router.post("/reset-password", status_code=status.HTTP_204_NO_CONTENT)
def reset_password(data: ResetPassword, db: DbSession) -> None:
    if not password_reset_service.reset_password(db, data.token, data.new_password, now()):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="This link is not valid or has expired.")


test_emails = SendLimit(most=5, seconds=3600)


@router.post("/me/test-email", status_code=status.HTTP_202_ACCEPTED)
def send_test_email(user: CurrentUser, request: Request) -> dict[str, str]:
    """Check that email works: sends a short message to the logged-in user."""
    refuse_for_demo(user)
    if not is_set_up():
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Email is not set up yet, so nothing was sent.")
    if not test_emails.allow(user.id):
        raise HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail="Too many test emails. Try again in an hour.")
    email = Email(to=user.email, subject="Test email from Smart Expense Tracker",
                  text="Email is working. You will get bill reminders here.",
                  html=page("Email is working", ["You will get bill reminders here."],
                            ("Open the app", site_url(request))))
    try:
        send_email(email)
    except EmailError as error:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY,
                            detail=f"The email could not be sent: {error}") from None
    return {"detail": f"Test email sent to {user.email}"}


# ---------- Two-factor login settings ----------
def _check_code(db: DbSession, user: User, code: str) -> None:
    if not two_factor_service.verify(db, user, code, now()):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="That code is not right")


@router.post("/2fa/setup", response_model=TwoFactorSetup)
def start_two_factor(user: CurrentUser, db: DbSession):
    """Step 1: a QR code for the authenticator app. Not active until confirmed."""
    refuse_for_demo(user)
    if user.totp_enabled:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Two-factor login is already on")
    secret, uri, qr = two_factor_service.start_setup(db, user)
    return TwoFactorSetup(secret=secret, otpauth_uri=uri, qr_png=qr)


@router.post("/2fa/enable", response_model=BackupCodes)
def enable_two_factor(data: TwoFactorCode, user: CurrentUser, db: DbSession):
    """Step 2: the first code from the app proves it was set up. Returns backup codes."""
    if user.totp_enabled:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="Two-factor login is already on")
    codes = two_factor_service.confirm_setup(db, user, data.code, now())
    if codes is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="That code is not right. Scan the QR code again and retry.")
    return BackupCodes(backup_codes=codes)


@router.post("/2fa/backup-codes", response_model=BackupCodes)
def new_backup_codes(data: TwoFactorCode, user: CurrentUser, db: DbSession):
    """Replace the backup codes (the old ones stop working). Needs a current code."""
    if not user.totp_enabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Two-factor login is off")
    _check_code(db, user, data.code)
    return BackupCodes(backup_codes=two_factor_service.new_backup_codes(db, user))


@router.get("/2fa/backup-codes/left", response_model=int)
def backup_codes_left(user: CurrentUser, db: DbSession):
    return two_factor_service.backup_codes_left(db, user.id)


@router.post("/2fa/disable", status_code=status.HTTP_204_NO_CONTENT)
def disable_two_factor(data: TwoFactorDisable, user: CurrentUser, db: DbSession) -> None:
    """Turning it off needs BOTH the password and a code."""
    if not user.totp_enabled:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="Two-factor login is off")
    if not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The password is wrong")
    _check_code(db, user, data.code)
    two_factor_service.disable(db, user)
