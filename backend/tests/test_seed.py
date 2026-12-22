from __future__ import annotations

import asyncpg
import pytest

from app.core.config import Settings
from app.infrastructure.db.session import Database
from app.scripts.seed import seed
from tests.auth_utils import TEST_BOT_TOKEN, TEST_SECRET, unique_slug, unique_telegram_id


def _settings(database_url: str, slug: str, owners: list[int]) -> Settings:
    return Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        bot_token=TEST_BOT_TOKEN,
        secret_key=TEST_SECRET,
        default_business_slug=slug,
        default_business_name="MIZA Seed Test",
        owner_telegram_ids=owners,
    )


@pytest.mark.asyncio
async def test_seed_is_idempotent(database_url: str) -> None:
    slug = unique_slug("seed")
    owner_tg = unique_telegram_id()
    database = Database(database_url)
    try:
        async with database.session() as session:
            first = await seed(session, _settings(database_url, slug, [owner_tg]))
        async with database.session() as session:
            second = await seed(session, _settings(database_url, slug, [owner_tg]))

        assert first.business_created is True
        assert first.settings_created is True
        assert first.owners_created == 1
        assert second.business_created is False
        assert second.settings_created is False
        assert second.owners_created == 0
        assert second.owners_existing == 1

        conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
        try:
            assert await conn.fetchval("SELECT count(*) FROM businesses WHERE slug = $1", slug) == 1
            assert (
                await conn.fetchval(
                    "SELECT count(*) FROM business_memberships bm "
                    "JOIN businesses b ON b.id = bm.business_id "
                    "WHERE b.slug = $1 AND bm.role = 'OWNER'",
                    slug,
                )
                == 1
            )
        finally:
            await conn.close()
    finally:
        await database.dispose()


@pytest.mark.asyncio
async def test_seed_without_owner_ids_does_not_create_owner(database_url: str) -> None:
    slug = unique_slug("seed-no-owner")
    database = Database(database_url)
    try:
        async with database.session() as session:
            result = await seed(session, _settings(database_url, slug, []))
        assert result.owner_ids_missing is True
        assert result.owners_created == 0

        conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
        try:
            assert (
                await conn.fetchval(
                    "SELECT count(*) FROM business_memberships bm "
                    "JOIN businesses b ON b.id = bm.business_id "
                    "WHERE b.slug = $1 AND bm.role = 'OWNER'",
                    slug,
                )
                == 0
            )
        finally:
            await conn.close()
    finally:
        await database.dispose()
