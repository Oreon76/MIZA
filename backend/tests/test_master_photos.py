from pathlib import Path

from fastapi.testclient import TestClient

from app.application.catalog.photos import master_photo_url
from app.core.config import Settings
from app.main import create_app
from tests.auth_utils import TEST_BOT_TOKEN, TEST_SECRET


def _settings(database_url: str, master_photos_dir: Path) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        log_format="console",
        secret_key=TEST_SECRET,
        bot_token=TEST_BOT_TOKEN,
        bot_mode="disabled",
        redis_url=None,
        master_photos_dir=str(master_photos_dir),
    )


def test_master_photo_url_and_route(tmp_path: Path, database_url: str) -> None:
    photos = tmp_path / "masters"
    photos.mkdir()
    (photos / "alexander.jpg").write_bytes(b"jpeg-content")
    settings = _settings(database_url, photos)

    url = master_photo_url(settings, "alexander")
    assert url is not None
    assert url.startswith("/api/v1/master-photos/alexander.jpg?v=")
    assert master_photo_url(settings, "missing") is None

    with TestClient(create_app(settings)) as client:
        response = client.get("/api/v1/master-photos/alexander.jpg")
        assert response.status_code == 200
        assert response.content == b"jpeg-content"

        assert client.get("/api/v1/master-photos/missing.jpg").status_code == 404
        assert client.get("/api/v1/master-photos/..%2F.env").status_code == 404
