"""HTTP endpoints for the full backup: download everything as JSON, restore it later."""
import json
from datetime import date
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from app.dependencies import CurrentUser, DbSession
from app.routers.auth import refuse_for_demo
from app.schemas import BackupFile, RestoreResult
from app.security import verify_password
from app.services import backup_service

router = APIRouter(prefix="/api/backup", tags=["backup"])
MAX_FILE = 20 * 1024 * 1024


@router.get("", response_class=JSONResponse)
def download_backup(user: CurrentUser, db: DbSession):
    """All your data as one JSON file (not your password, receipt photos or household)."""
    name = f"expense-tracker-backup-{date.today().isoformat()}.json"
    return JSONResponse(
        backup_service.export(db, user),
        headers={"Content-Disposition": f'attachment; filename="{name}"',
                 "Cache-Control": "private, no-store"},
    )


def _first_problem(error: ValidationError) -> str:
    problem = error.errors()[0]
    where = " > ".join(str(part) for part in problem["loc"])
    return f"The file is not a valid backup ({where}: {problem['msg']})"


@router.post("/restore", response_model=RestoreResult)
async def restore_backup(
    user: CurrentUser,
    db: DbSession,
    file: Annotated[UploadFile, File(description="A backup file made by this app")],
    password: Annotated[str, Form(description="Your password, to confirm")],
):
    """REPLACE all your data with the backup file. Asks for your password first."""
    refuse_for_demo(user)
    if not verify_password(password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST,
                            detail="The password is wrong")
    raw = await file.read(MAX_FILE + 1)
    if len(raw) > MAX_FILE:
        raise HTTPException(status_code=413, detail="The file is too big (the limit is 20 MB)")
    try:
        backup = BackupFile.model_validate(json.loads(raw))
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise HTTPException(status_code=400, detail="This is not a JSON file") from None
    except ValidationError as error:
        raise HTTPException(status_code=422, detail=_first_problem(error)) from None
    return backup_service.restore(db, user, backup)
