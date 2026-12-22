from datetime import UTC, datetime
from uuid import UUID

import asyncpg
import pytest
import uuid6


def _asyncpg_url(database_url: str) -> str:
    return database_url.replace("+asyncpg", "")


def _unique_slug(prefix: str) -> str:
    return f"{prefix}-{uuid6.uuid7().hex[:10]}"


def _unique_telegram_id() -> int:
    return 1_000_000_000 + (uuid6.uuid7().int % 1_000_000_000)


async def _connect(database_url: str) -> asyncpg.Connection:
    return await asyncpg.connect(_asyncpg_url(database_url))


async def test_schema_and_critical_constraints(database_url: str) -> None:
    conn = await _connect(database_url)
    try:
        tables = {
            row["table_name"]
            for row in await conn.fetch(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"
            )
        }
        expected = {
            "businesses",
            "business_settings",
            "business_hours",
            "users",
            "business_memberships",
            "business_clients",
            "platform_admins",
            "service_categories",
            "services",
            "masters",
            "master_services",
            "promos",
            "master_working_hours",
            "schedule_exceptions",
            "appointments",
            "appointment_status_history",
            "notification_templates",
            "notifications",
            "notification_preferences",
            "notification_campaigns",
            "reviews",
            "audit_log",
            "idempotency_keys",
            "refresh_tokens",
        }
        assert expected.issubset(tables)

        assert (
            await conn.fetchval("SELECT count(*) FROM pg_extension WHERE extname = 'btree_gist'")
            == 1
        )
        assert (
            await conn.fetchval(
                "SELECT count(*) FROM pg_constraint WHERE conname = 'appointments_no_overlap'"
            )
            == 1
        )
        assert (
            await conn.fetchval(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'master_services' AND column_name = 'business_id'"
            )
            == 1
        )
        assert (
            await conn.fetchval(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'users' AND column_name IN ("
                "'privacy_accepted_at', 'privacy_version', 'deletion_requested_at', "
                "'anonymized_at', 'auth_version')"
            )
            == 5
        )
        assert (
            await conn.fetchval(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'refresh_tokens' AND column_name IN "
                "('token_hash', 'family_id', 'auth_version', 'revoked_at', 'replaced_by_id')"
            )
            == 5
        )
        assert (
            await conn.fetchval(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'notification_preferences' AND column_name IN "
                "('reminder_24h_enabled', 'reminder_2h_enabled', 'service_enabled')"
            )
            == 3
        )
        assert (
            await conn.fetchval(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'masters' AND column_name IN "
                "('rating_average', 'reviews_count')"
            )
            == 2
        )
        assert (
            await conn.fetchval(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_name = 'services' AND column_name = 'price_from'"
            )
            == 1
        )
        assert (
            await conn.fetchval(
                "SELECT count(*) FROM pg_constraint "
                "WHERE conrelid = 'notifications'::regclass AND contype = 'c' "
                "AND pg_get_constraintdef(oid) LIKE '%PROCESSING%' "
                "AND pg_get_constraintdef(oid) LIKE '%DEAD%'"
            )
            == 1
        )
    finally:
        await conn.close()


async def test_exclusion_constraint_blocks_double_booking(database_url: str) -> None:
    conn = await _connect(database_url)
    try:
        business_id = uuid6.uuid7()
        user_id = uuid6.uuid7()
        client_id = uuid6.uuid7()
        category_id = uuid6.uuid7()
        service_id = uuid6.uuid7()
        master_id = uuid6.uuid7()

        await conn.execute(
            "INSERT INTO businesses (id, slug, name) VALUES ($1, $2, $3)",
            business_id,
            _unique_slug("miza-test"),
            "MIZA Test",
        )
        await conn.execute(
            "INSERT INTO users (id, telegram_id, first_name) VALUES ($1, $2, $3)",
            user_id,
            _unique_telegram_id(),
            "Test",
        )
        await conn.execute(
            "INSERT INTO business_clients (id, business_id, user_id) VALUES ($1, $2, $3)",
            client_id,
            business_id,
            user_id,
        )
        await conn.execute(
            "INSERT INTO service_categories (id, business_id, name, slug) VALUES ($1, $2, $3, $4)",
            category_id,
            business_id,
            "Hair",
            "hair",
        )
        await conn.execute(
            "INSERT INTO services "
            "(id, business_id, category_id, name, slug, price_minor, duration_minutes) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7)",
            service_id,
            business_id,
            category_id,
            "Haircut",
            "haircut",
            350000,
            60,
        )
        await conn.execute(
            "INSERT INTO masters (id, business_id, name, slug) VALUES ($1, $2, $3, $4)",
            master_id,
            business_id,
            "Artem",
            "artem",
        )

        start = datetime(2026, 12, 1, 10, 0, tzinfo=UTC)
        end = datetime(2026, 12, 1, 11, 0, tzinfo=UTC)

        async def insert_appointment(
            appointment_id: UUID,
            status: str,
            slot_start: datetime,
            slot_end: datetime,
        ) -> None:
            await conn.execute(
                "INSERT INTO appointments "
                "(id, business_id, client_user_id, master_id, service_id, status, "
                "start_at, end_at, blocked_from, blocked_to, price_minor, "
                "duration_minutes, service_name_snapshot, master_name_snapshot) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14)",
                appointment_id,
                business_id,
                user_id,
                master_id,
                service_id,
                status,
                slot_start,
                slot_end,
                slot_start,
                slot_end,
                350000,
                60,
                "Haircut",
                "Artem",
            )

        await insert_appointment(uuid6.uuid7(), "CONFIRMED", start, end)

        with pytest.raises(asyncpg.exceptions.ExclusionViolationError):
            await insert_appointment(
                uuid6.uuid7(),
                "CONFIRMED",
                datetime(2026, 12, 1, 10, 30, tzinfo=UTC),
                datetime(2026, 12, 1, 11, 30, tzinfo=UTC),
            )

        # A cancelled record must not block the slot.
        await insert_appointment(uuid6.uuid7(), "CANCELLED_BY_CLIENT", start, end)
    finally:
        await conn.close()


async def test_master_services_cannot_cross_tenants(database_url: str) -> None:
    conn = await _connect(database_url)
    try:
        business_a = uuid6.uuid7()
        business_b = uuid6.uuid7()
        master_b = uuid6.uuid7()
        category_a = uuid6.uuid7()
        service_a = uuid6.uuid7()

        await conn.execute(
            "INSERT INTO businesses (id, slug, name) VALUES ($1, $2, $3)",
            business_a,
            _unique_slug("tenant-a"),
            "Tenant A",
        )
        await conn.execute(
            "INSERT INTO businesses (id, slug, name) VALUES ($1, $2, $3)",
            business_b,
            _unique_slug("tenant-b"),
            "Tenant B",
        )
        await conn.execute(
            "INSERT INTO service_categories (id, business_id, name, slug) VALUES ($1, $2, $3, $4)",
            category_a,
            business_a,
            "Hair",
            "hair-a",
        )
        await conn.execute(
            "INSERT INTO services "
            "(id, business_id, category_id, name, slug, price_minor, duration_minutes) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7)",
            service_a,
            business_a,
            category_a,
            "Haircut",
            "haircut-a",
            350000,
            60,
        )
        await conn.execute(
            "INSERT INTO masters (id, business_id, name, slug) VALUES ($1, $2, $3, $4)",
            master_b,
            business_b,
            "Other Master",
            "other-master",
        )

        with pytest.raises(asyncpg.exceptions.ForeignKeyViolationError):
            await conn.execute(
                "INSERT INTO master_services (business_id, master_id, service_id) "
                "VALUES ($1, $2, $3)",
                business_a,
                master_b,
                service_a,
            )
    finally:
        await conn.close()
