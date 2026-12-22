from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from uuid import UUID, uuid4

import pytest
from fakeredis.aioredis import FakeRedis
from fastapi.testclient import TestClient

from app.infrastructure.db.models import Notification
from app.infrastructure.db.session import Database
from app.main import create_app
from tests.auth_utils import build_init_data, unique_telegram_id
from tests.booking_utils import app_settings, create_booking_setup


async def _login(client: TestClient, slug: str, telegram_id: int) -> dict[str, Any]:
    response = client.post(
        "/api/v1/auth/telegram",
        json={
            "init_data": build_init_data(telegram_id=telegram_id),
            "business_slug": slug,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


@pytest.mark.asyncio
async def test_notification_preferences_and_history(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(app_settings(database_url), redis_client=redis)) as client:
            auth = await _login(client, setup["slug"], unique_telegram_id())
            headers = {"Authorization": f"Bearer {auth['access_token']}"}
            initial = client.get("/api/v1/me/notification-preferences", headers=headers)
            assert initial.status_code == 200, initial.text
            assert initial.json() == {
                "reminders_enabled": True,
                "reminder_24h_enabled": True,
                "reminder_2h_enabled": True,
                "service_enabled": True,
                "promos_enabled": False,
            }

            updated = client.patch(
                "/api/v1/me/notification-preferences",
                json={"reminder_2h_enabled": False, "service_enabled": False},
                headers=headers,
            )
            assert updated.status_code == 200
            assert updated.json()["reminder_2h_enabled"] is False
            assert updated.json()["service_enabled"] is False

            database = Database(database_url)
            try:
                async with database.session() as session:
                    notification = Notification(
                        business_id=UUID(auth["business"]["id"]),
                        user_id=UUID(auth["user"]["id"]),
                        type="booking_confirmed_client",
                        status="SENT",
                        scheduled_at=datetime.now(UTC),
                        next_attempt_at=datetime.now(UTC),
                        sent_at=datetime.now(UTC),
                        attempts=1,
                        dedupe_key=f"api-history-{uuid4().hex}",
                        payload={"notification_type": "booking_confirmed_client"},
                        last_error="telegram_forbidden",
                    )
                    session.add(notification)
                    await session.commit()
            finally:
                await database.dispose()

            history = client.get("/api/v1/me/notifications", headers=headers)
            assert history.status_code == 200
            assert history.json()["items"][0]["type"] == "booking_confirmed_client"
            assert history.json()["items"][0]["last_error"] == "telegram_forbidden"

            no_auth = client.get("/api/v1/me/notifications")
            assert no_auth.status_code == 401
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_notification_history_is_tenant_scoped(database_url: str) -> None:
    first = await create_booking_setup(database_url)
    second = await create_booking_setup(database_url)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(app_settings(database_url), redis_client=redis)) as client:
            auth_a = await _login(client, first["slug"], unique_telegram_id())
            auth_b = await _login(client, second["slug"], unique_telegram_id())
            database = Database(database_url)
            try:
                async with database.session() as session:
                    session.add(
                        Notification(
                            business_id=UUID(auth_a["business"]["id"]),
                            user_id=UUID(auth_a["user"]["id"]),
                            type="booking_confirmed_client",
                            status="SENT",
                            scheduled_at=datetime.now(UTC),
                            next_attempt_at=datetime.now(UTC),
                            attempts=1,
                            dedupe_key=f"api-tenant-history-{uuid4().hex}",
                            payload={},
                        )
                    )
                    await session.commit()
            finally:
                await database.dispose()

            first_history = client.get(
                "/api/v1/me/notifications",
                headers={"Authorization": f"Bearer {auth_a['access_token']}"},
            )
            second_history = client.get(
                "/api/v1/me/notifications",
                headers={"Authorization": f"Bearer {auth_b['access_token']}"},
            )
            assert len(first_history.json()["items"]) == 1
            assert second_history.json()["items"] == []
    finally:
        await redis.aclose()
