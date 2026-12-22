from __future__ import annotations

import asyncpg
import uuid6
from fakeredis.aioredis import FakeRedis
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from tests.auth_utils import create_business, unique_slug


def _client(database_url: str) -> TestClient:
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        secret_key="test-secret-key-for-miza-frontend-foundation",
        bot_token="123456:TEST",
        redis_url="redis://localhost:6379/0",
    )
    return TestClient(create_app(settings, redis_client=FakeRedis(decode_responses=True)))


async def _seed_contacts(database_url: str, business_id: object) -> None:
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "INSERT INTO business_settings "
            "(business_id, description, address, phone, telegram_username, map_url) "
            "VALUES ($1, $2, $3, $4, $5, $6)",
            business_id,
            "Барбершоп в центре",
            "Москва, ул. Примерная, 1",
            "+79991234567",
            "miza_barbershop",
            "https://maps.example.test/miza",
        )
        await conn.execute(
            "INSERT INTO business_hours "
            "(id, business_id, weekday, starts_at, ends_at, is_closed) "
            "VALUES ($1, $2, 1, '10:00', '22:00', false)",
            uuid6.uuid7(),
            business_id,
        )
    finally:
        await conn.close()


async def test_public_business_returns_only_public_fields(database_url: str) -> None:
    slug = unique_slug("public-biz")
    business_id = await create_business(database_url, slug)
    await _seed_contacts(database_url, business_id)

    with _client(database_url) as client:
        response = client.get(f"/api/v1/b/{slug}")
        assert response.status_code == 200
        body = response.json()
        assert body["slug"] == slug
        assert body["name"] == f"Test {slug}"
        assert body["address"] == "Москва, ул. Примерная, 1"
        assert body["phone"] == "+79991234567"
        assert body["telegram_username"] == "miza_barbershop"
        assert body["hours"][0]["weekday"] == 1
        assert "clients" not in body
        assert "owner" not in body


async def test_public_business_unknown_and_suspended(database_url: str) -> None:
    slug = unique_slug("hidden-biz")
    await create_business(database_url, slug, status="suspended")
    with _client(database_url) as client:
        missing = client.get("/api/v1/b/does-not-exist-xyz")
        assert missing.status_code == 404
        assert missing.json()["code"] == "BUSINESS_NOT_FOUND"

        suspended = client.get(f"/api/v1/b/{slug}")
        assert suspended.status_code == 403
        assert suspended.json()["code"] == "BUSINESS_SUSPENDED"
