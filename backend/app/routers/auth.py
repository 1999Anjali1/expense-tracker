"""Register, log in, see who is logged in, and the account settings."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm

from app.dependencies import CurrentUser, DbSession
from app.schemas import (
    CURRENCIES,
    AccountDelete,
    PasswordChange,
    SettingsUpdate,
    Token,
    UserCreate,
    UserRead,
)
from app.security import create_access_token, verify_password
from app.services import user_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(data: UserCreate, db: DbSession):
    if user_service.get_user_by_email(db, data.email):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT,
                            detail="An account with this email already exists")
    return user_service.create_user(db, data)


@router.post("/login", response_model=Token)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DbSession):
    """Log in with email (in the 'username' field) and password. Returns a JWT access token."""
    user = user_service.authenticate(db, form.username, form.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Wrong email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return Token(access_token=create_access_token(user.id))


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


@router.put("/me/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(data: PasswordChange, user: CurrentUser, db: DbSession) -> None:
    if data.new_password == data.current_password:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The new password must be different from the current one")
    if not user_service.change_password(db, user, data.current_password, data.new_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The current password is wrong")


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
def delete_account(data: AccountDelete, user: CurrentUser, db: DbSession) -> None:
    """Permanently delete the account and all its data. The password must be given again."""
    if not verify_password(data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The password is wrong")
    user_service.delete_account(db, user)
