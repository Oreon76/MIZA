from __future__ import annotations

from datetime import date, datetime, time, timedelta
from typing import Any
from uuid import UUID

import asyncpg
import uuid6

from app.application.auth.service import AuthContext
from app.core.config import Settings
from app.infrastructure.db.models import Business, User
from app.infrastructure.db.session import Database
from tests.auth_utils import TEST_BOT_TOKEN


async def create_booking_setup(
    database_url: str,
    *,
    timezone_name: str = "UTC",
    duration_minutes: int = 60,
    price_minor: int = 300000,
    day_start: time = time(10),
    day_end: time = time(22),
    weekdays: tuple[int, ...] = (1, 2, 3, 4, 5),
    break_start: time | None = None,
    break_end: time | None = None,
    lead_minutes: int = 0,
    horizon_days: int = 60,
    slot_step_minutes: int = 30,
    cancellation_cutoff_minutes: int = 120,
    reschedule_cutoff_minutes: int = 120,
) -> dict[str, Any]:
    slug = f"book-{uuid6.uuid7().hex}"
    business_id = uuid6.uuid7()
    category_id = uuid6.uuid7()
    service_id = uuid6.uuid7()
    master_id = uuid6.uuid7()
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "INSERT INTO businesses (id, slug, name, status, timezone) "
            "VALUES ($1, $2, $3, 'active', $4)",
            business_id,
            slug,
            "МИЗА Тест",
            timezone_name,
        )
        await conn.execute(
            "INSERT INTO business_settings "
            "(business_id, address, booking_lead_minutes, booking_horizon_days, "
            "slot_step_minutes, cancellation_cutoff_minutes, reschedule_cutoff_minutes) "
            "VALUES ($1, $2, $3, $4, $5, $6, $7)",
            business_id,
            "Москва, ул. Тестовая, 1",
            lead_minutes,
            horizon_days,
            slot_step_minutes,
            cancellation_cutoff_minutes,
            reschedule_cutoff_minutes,
        )
        await conn.execute(
            "INSERT INTO service_categories (id, business_id, name, slug) "
            "VALUES ($1, $2, 'Стрижки', 'hair')",
            category_id,
            business_id,
        )
        await conn.execute(
            "INSERT INTO services "
            "(id, business_id, category_id, name, slug, description, price_minor, "
            "duration_minutes, is_active) VALUES ($1, $2, $3, $4, $5, $6, $7, $8, true)",
            service_id,
            business_id,
            category_id,
            "Мужская стрижка",
            "haircut",
            "Классическая или современная форма",
            price_minor,
            duration_minutes,
        )
        await conn.execute(
            "INSERT INTO masters (id, business_id, name, slug, specialization, bio, is_active) "
            "VALUES ($1, $2, $3, 'ivan', $4, $5, true)",
            master_id,
            business_id,
            "Иван Петров",
            "Топ-мастер",
            "Барбер MIZA. Специализируется на классических и современных мужских стрижках, "
            "оформлении бороды и подборе образа. Внимательно относится к деталям и помогает "
            "выбрать форму, которая подчёркивает характер.",
        )
        await conn.execute(
            "INSERT INTO master_services (business_id, master_id, service_id) VALUES ($1, $2, $3)",
            business_id,
            master_id,
            service_id,
        )
        for weekday in weekdays:
            await conn.execute(
                "INSERT INTO business_hours "
                "(id, business_id, weekday, starts_at, ends_at, is_closed) "
                "VALUES ($1, $2, $3, $4, $5, false)",
                uuid6.uuid7(),
                business_id,
                weekday,
                day_start,
                day_end,
            )
            await conn.execute(
                "INSERT INTO master_working_hours "
                "(id, master_id, weekday, starts_at, ends_at, break_starts_at, break_ends_at) "
                "VALUES ($1, $2, $3, $4, $5, $6, $7)",
                uuid6.uuid7(),
                master_id,
                weekday,
                day_start,
                day_end,
                break_start,
                break_end,
            )
        return {
            "slug": slug,
            "business_id": business_id,
            "service_id": service_id,
            "master_id": master_id,
            "category_id": category_id,
        }
    finally:
        await conn.close()


async def create_client_user(database_url: str, business_id: UUID, telegram_id: int) -> UUID:
    user_id = uuid6.uuid7()
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        await conn.execute(
            "INSERT INTO users (id, telegram_id, first_name) VALUES ($1, $2, $3)",
            user_id,
            telegram_id,
            "Клиент",
        )
        await conn.execute(
            "INSERT INTO business_clients (id, business_id, user_id) VALUES ($1, $2, $3)",
            uuid6.uuid7(),
            business_id,
            user_id,
        )
    finally:
        await conn.close()
    return user_id


async def load_auth(
    database_url: str,
    business_id: UUID,
    user_id: UUID,
) -> AuthContext:
    database = Database(database_url)
    try:
        async with database.session() as session:
            user = await session.get(User, user_id)
            business = await session.get(Business, business_id)
            if user is None or business is None:
                raise AssertionError("booking fixture user/business missing")
            return AuthContext(
                user=user,
                business=business,
                role="CLIENT",
                memberships=[],
                auth_version=user.auth_version,
                jti="test-jti",
            )
    finally:
        await database.dispose()


def app_settings(database_url: str, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "_env_file": None,
        "app_env": "test",
        "database_url": database_url,
        "secret_key": "test-secret-key-for-miza-booking",
        "bot_token": TEST_BOT_TOKEN,
        "redis_url": "redis://localhost:6379/0",
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def local_noon(day: date, timezone_name: str = "UTC") -> datetime:
    from zoneinfo import ZoneInfo

    return datetime.combine(day, time(12), tzinfo=ZoneInfo(timezone_name))


def next_weekday(start: date, weekday: int) -> date:
    offset = (weekday - start.isoweekday()) % 7
    return start + timedelta(days=offset)
