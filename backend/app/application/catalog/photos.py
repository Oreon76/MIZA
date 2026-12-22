from __future__ import annotations

from pathlib import Path

from app.core.config import Settings

SUPPORTED_PHOTO_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".avif")


def _photo_url(directory: str, slug: str, route: str) -> str | None:
    root = Path(directory)
    for extension in SUPPORTED_PHOTO_EXTENSIONS:
        path = root / f"{slug}{extension}"
        if path.is_file():
            version = path.stat().st_mtime_ns
            return f"/api/v1/{route}/{slug}{extension}?v={version}"
    return None


def service_photo_url(settings: Settings, slug: str) -> str | None:
    return _photo_url(settings.service_photos_dir, slug, "service-photos")


def master_photo_url(settings: Settings, slug: str) -> str | None:
    return _photo_url(settings.master_photos_dir, slug, "master-photos")
