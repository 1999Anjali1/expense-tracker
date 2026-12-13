"""Register, log in and out, refresh the session, and the account settings.

How login works:
- POST /login returns a short-lived ACCESS token in the JSON body (the app keeps it in memory
  and sends it as "Authorization: Bearer ...") and sets a REFRESH token as an httpOnly cookie.
- When the access token expires, POST /refresh uses the cookie to get a new one. The refresh
  token is replaced every time (rotation). JavaScript can never read the cookie.
"""
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response, status
from fastapi.security import OAuth2PasswordRequestForm

from app.config import settings
from app.dependencies import CurrentUser, DbSession
from app.models import User
from app.schemas import (
    CURRENCIES,
    AccountDelete,
    PasswordChange,
    SessionRead,
    SettingsUpdate,
    Token,
    UserCreate,
    UserRead,
)
from app.security import create_access_token, verify_password
from app.services import session_service, user_service

router = APIRouter(prefix="/api/auth", tags=["auth"])

REFRESH_COOKIE = "refresh_token"
COOKIE_PATH = "/api/auth"              # the browser sends the cookie ONLY to these endpoints
LOCAL_HOSTS = {"localhost", "127.0.0.1"}

RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def now() -> datetime:
    return datetime.now(UTC)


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


@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], request: Request,
          response: Response, db: DbSession):
    """Log in with email (in the 'username' field) and password."""
    user = user_service.authenticate(db, form.username, form.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Wrong email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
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
    return user_service.change_currency(db, user, data.currency)


@router.put("/me/password", response_model=Token)
def change_password(data: PasswordChange, request: Request, response: Response,
                    user: CurrentUser, db: DbSession):
    """Change the password. Every OTHER device is logged out; this one gets a fresh session."""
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
    if not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The password is wrong")
    user_service.delete_account(db, user)
    clear_refresh_cookie(response)
