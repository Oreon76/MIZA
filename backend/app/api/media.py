from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

router = APIRouter(tags=["media"])

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".avif"}


def _photo_path(directory: str, filename: str) -> Path | None:
    if filename != Path(filename).name or Path(filename).suffix.lower() not in ALLOWED_EXTENSIONS:
        return None

    root = Path(directory).resolve()
    path = (root / filename).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None
    return path


def _file(path: Path) -> FileResponse:
    return FileResponse(
        path,
        headers={"Cache-Control": "public, max-age=0, must-revalidate"},
    )


@router.get("/service-photos/{filename}", include_in_schema=False)
async def service_photo(filename: str, request: Request) -> FileResponse:
    path = _photo_path(request.app.state.settings.service_photos_dir, filename)
    if path is None:
        raise HTTPException(status_code=404, detail="Not found")
    return _file(path)


@router.get("/master-photos/{filename}", include_in_schema=False)
async def master_photo(filename: str, request: Request) -> FileResponse:
    path = _photo_path(request.app.state.settings.master_photos_dir, filename)
    if path is None:
        raise HTTPException(status_code=404, detail="Not found")
    return _file(path)
