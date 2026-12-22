from __future__ import annotations

import asyncpg
import pytest

from app.infrastructure.db.session import Database
from app.scripts.seed_catalog import seed_catalog
from tests.booking_utils import app_settings, create_booking_setup


@pytest.mark.asyncio
async def test_catalog_seed_is_idempotent_and_keeps_duplicate_names(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    settings = app_settings(database_url, default_business_slug=setup["slug"])
    database = Database(database_url)
    try:
        async with database.session() as session:
            first = await seed_catalog(session, settings)
        async with database.session() as session:
            second = await seed_catalog(session, settings)
        assert first == (32, 0)
        assert second == (0, 32)

        conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
        try:
            assert (
                await conn.fetchval(
                    "SELECT count(*) FROM services WHERE business_id = $1",
                    setup["business_id"],
                )
                == 33
            )
            assert (
                await conn.fetchval(
                    "SELECT count(*) FROM service_categories WHERE business_id = $1",
                    setup["business_id"],
                )
                == 4
            )
            royal = await conn.fetch(
                "SELECT price_minor FROM services "
                "WHERE business_id = $1 AND name = 'Королевское Бритье' "
                "ORDER BY price_minor",
                setup["business_id"],
            )
            assert [row["price_minor"] for row in royal] == [100_000, 130_000]
            masks = await conn.fetch(
                "SELECT duration_minutes FROM services "
                "WHERE business_id = $1 AND name = 'Черная маска' "
                "ORDER BY duration_minutes",
                setup["business_id"],
            )
            assert [row["duration_minutes"] for row in masks] == [10, 30]
            assert (
                await conn.fetchval(
                    "SELECT price_from FROM services "
                    "WHERE business_id = $1 AND slug = 'chemical-perm'",
                    setup["business_id"],
                )
                is True
            )
            assert (
                await conn.fetchval(
                    "SELECT count(*) FROM master_services WHERE business_id = $1",
                    setup["business_id"],
                )
                == 20
            )
        finally:
            await conn.close()
    finally:
        await database.dispose()
