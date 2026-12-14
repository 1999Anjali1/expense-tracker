"""HTTP endpoints for tags: the list with totals, rename (or merge) and delete."""
from datetime import date

from fastapi import APIRouter, HTTPException, status

from app.dependencies import CurrentUser, DbSession
from app.schemas import TagRename, TagSummary, clean_tag
from app.services import tag_service

router = APIRouter(prefix="/api/tags", tags=["tags"])


def _name(raw: str) -> str:
    try:
        return clean_tag(raw)
    except ValueError:
        raise HTTPException(status_code=404, detail="Tag not found") from None


@router.get("", response_model=list[TagSummary])
def list_tags(user: CurrentUser, db: DbSession, date_from: date | None = None,
              date_to: date | None = None):
    """Every tag you use, with how many expenses have it and their total (biggest first)."""
    if date_from and date_to and date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be before date_to")
    return tag_service.summary(db, user.id, date_from, date_to)


@router.put("/{name}", response_model=list[TagSummary])
def rename_tag(name: str, data: TagRename, user: CurrentUser, db: DbSession):
    """Rename a tag on all your expenses. Renaming onto an existing tag merges them."""
    try:
        tag_service.rename(db, user.id, _name(name), data.name)
    except tag_service.TagNotFound:
        raise HTTPException(status_code=404, detail="Tag not found") from None
    return tag_service.summary(db, user.id)


@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_tag(name: str, user: CurrentUser, db: DbSession) -> None:
    """Take the tag off all your expenses (the expenses stay)."""
    try:
        tag_service.remove(db, user.id, _name(name))
    except tag_service.TagNotFound:
        raise HTTPException(status_code=404, detail="Tag not found") from None
