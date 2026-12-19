"""Serve the built Angular app from FastAPI, so the whole app runs as ONE service."""
import mimetypes
from pathlib import Path

from starlette.exceptions import HTTPException
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

# In the Docker image the Angular build is copied to backend/static
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

# The installable-app (PWA) manifest; not every system knows this file type
mimetypes.add_type("application/manifest+json", ".webmanifest")


class SinglePageApp(StaticFiles):
    """Like StaticFiles, but unknown paths (e.g. /dashboard) return index.html,
    so Angular's router can handle them. Unknown /api/... paths still give 404."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        try:
            return await super().get_response(path, scope)
        except HTTPException as error:
            if error.status_code == 404 and not path.startswith("api"):
                return await super().get_response("index.html", scope)
            raise
