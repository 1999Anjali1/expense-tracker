"""Things many endpoints need: a database session and the logged-in user."""
from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.observability import remember_user
from app.security import read_access_token

DbSession = Annotated[Session, Depends(get_db)]

# Reads "Authorization: Bearer <token>" from the request. tokenUrl powers the Authorize button.
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def get_current_user(token: Annotated[str, Depends(oauth2_scheme)], db: DbSession) -> User:
    not_logged_in = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Not logged in or the session has expired",
        headers={"WWW-Authenticate": "Bearer"},
    )
    claims = read_access_token(token)
    if claims is None:
        raise not_logged_in
    user_id, version = claims
    user = db.get(User, user_id)
    if user is None or user.token_version != version:   # deleted, or logged out everywhere
        raise not_logged_in
    remember_user(user.id)          # logs and error reports now know who it was (id only)
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
