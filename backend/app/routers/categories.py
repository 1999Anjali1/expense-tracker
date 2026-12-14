"""HTTP endpoints for the user's categories: the built-in ones plus their own."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.dependencies import CurrentUser, DbSession
from app.models import CustomCategory
from app.schemas import CategoryIn, CategoryRead, CategoryUpdate
from app.services import category_service

router = APIRouter(prefix="/api/categories/mine", tags=["categories"])


def check_categories(db: Session, user_id: int, *names: str) -> None:
    """Used by other routers too: refuse category names the user does not have."""
    try:
        category_service.ensure_exist(db, user_id, names)
    except category_service.UnknownCategory:
        raise HTTPException(status_code=422, detail="This category does not exist") from None


def get_category_or_404(category_id: int, user: CurrentUser, db: DbSession) -> CustomCategory:
    category = category_service.get_custom(db, user.id, category_id)
    if category is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Category not found")
    return category


FoundCategory = Annotated[CustomCategory, Depends(get_category_or_404)]


def read(db: Session, user_id: int, category_id: int) -> CategoryRead:
    return next(c for c in category_service.list_categories(db, user_id) if c.id == category_id)


@router.get("", response_model=list[CategoryRead])
def list_categories(user: CurrentUser, db: DbSession):
    """Built-in categories first, then your own (with colour, icon and how often used)."""
    return category_service.list_categories(db, user.id)


@router.post("", response_model=CategoryRead, status_code=status.HTTP_201_CREATED)
def create_category(data: CategoryIn, user: CurrentUser, db: DbSession):
    try:
        category = category_service.create(db, user.id, data)
    except category_service.CategoryError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    return read(db, user.id, category.id)


@router.put("/{category_id}", response_model=CategoryRead)
def update_category(data: CategoryUpdate, category: FoundCategory, user: CurrentUser,
                    db: DbSession):
    """Rename (also on all your expenses), change colour or icon, hide or show."""
    try:
        category_service.change(db, category, data)
    except category_service.CategoryError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
    return read(db, user.id, category.id)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category: FoundCategory, db: DbSession,
                    move_to: Annotated[str, Query(max_length=20)] = "Other") -> None:
    """Delete one of your categories. Its expenses move to `move_to` (default "Other")."""
    try:
        category_service.remove(db, category, move_to)
    except category_service.CategoryError as error:
        raise HTTPException(status_code=409, detail=str(error)) from None
