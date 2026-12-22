from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import asyncpg
from fakeredis.aioredis import FakeRedis
from fastapi.testclient import TestClient

from app.main import create_app
from tests.auth_utils import (
    build_init_data,
    create_business,
    create_owner,
    unique_slug,
    unique_telegram_id,
)
from tests.booking_utils import app_settings, create_booking_setup, next_weekday

DEV_DEVELOPER_TELEGRAM_ID_1 = 777_000_123
DEV_DEVELOPER_TELEGRAM_ID_2 = 777_000_456


def _client(
    database_url: str,
    *,
    main_developer_telegram_id_1: int | None = DEV_DEVELOPER_TELEGRAM_ID_1,
    main_developer_telegram_id_2: int | None = DEV_DEVELOPER_TELEGRAM_ID_2,
    developer_stats_since: datetime | None = None,
) -> TestClient:
    return TestClient(
        create_app(
            app_settings(
                database_url,
                main_developer_telegram_id_1=main_developer_telegram_id_1,
                main_developer_telegram_id_2=main_developer_telegram_id_2,
                developer_stats_since=developer_stats_since,
            ),
            redis_client=FakeRedis(decode_responses=True),
        )
    )


def _login(client: TestClient, slug: str, telegram_id: int) -> dict[str, Any]:
    response = client.post(
        "/api/v1/auth/telegram",
        json={
            "init_data": build_init_data(telegram_id=telegram_id),
            "business_slug": slug,
        },
    )
    assert response.status_code == 200, response.text
    return response.json()


def _auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _expected_overview(database_url: str) -> dict[str, int]:
    conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
    try:
        businesses = await conn.fetchval("SELECT count(*) FROM businesses WHERE deleted_at IS NULL")
        users = await conn.fetchval(
            "SELECT count(*) FROM users WHERE deleted_at IS NULL AND anonymized_at IS NULL"
        )
        row = await conn.fetchrow(
            "SELECT count(*) AS total, "
            "count(*) FILTER (WHERE status = 'CONFIRMED') AS active, "
            "count(*) FILTER (WHERE status IN ('CANCELLED_BY_CLIENT', 'CANCELLED_BY_OWNER')) "
            "AS cancelled, "
            "count(*) FILTER (WHERE status = 'COMPLETED') AS completed, "
            "coalesce(sum(price_minor) FILTER (WHERE status IN ('CONFIRMED', 'COMPLETED') "
            "AND currency = 'RUB'), 0) AS revenue_minor "
            "FROM appointments WHERE status <> 'RESCHEDULED'"
        )
        return {
            "businesses": int(businesses or 0),
            "users": int(users or 0),
            "appointments": int(row["total"] or 0),
            "active_appointments": int(row["active"] or 0),
            "cancelled_appointments": int(row["cancelled"] or 0),
            "completed_appointments": int(row["completed"] or 0),
            "revenue_minor": int(row["revenue_minor"] or 0),
            "currency": "RUB",
            "stats_since": None,
        }
    finally:
        await conn.close()


async def test_main_developer_role_and_panel_access(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    day = next_weekday(date.today() + timedelta(days=1), 1)
    developer_telegram_id_1 = unique_telegram_id()
    developer_telegram_id_2 = unique_telegram_id()

    with _client(
        database_url,
        main_developer_telegram_id_1=developer_telegram_id_1,
        main_developer_telegram_id_2=developer_telegram_id_2,
    ) as client:
        developer = _login(client, setup["slug"], developer_telegram_id_1)
        assert developer["role"] == "MAIN_DEVELOPER"
        assert developer["business_role"] == "CLIENT"
        assert developer["is_main_developer"] is True
        headers = _auth_headers(developer["access_token"])

        second_developer = _login(client, setup["slug"], developer_telegram_id_2)
        assert second_developer["role"] == "MAIN_DEVELOPER"
        assert second_developer["business_role"] == "CLIENT"
        assert second_developer["is_main_developer"] is True
        second_headers = _auth_headers(second_developer["access_token"])

        client_auth = _login(client, setup["slug"], unique_telegram_id())
        owner_slug = unique_slug("dev-owner")
        owner_business_id = await create_business(database_url, owner_slug)
        owner_telegram_id = unique_telegram_id()
        await create_owner(database_url, owner_business_id, owner_telegram_id)
        owner = _login(client, owner_slug, owner_telegram_id)
        assert owner["role"] == "OWNER"
        assert owner["is_main_developer"] is False

        # Unauthenticated and invalid tokens are 403 on Developer API.
        assert client.get("/api/v1/developer/overview").status_code == 403
        assert (
            client.get(
                "/api/v1/developer/overview",
                headers=_auth_headers("not-a-jwt"),
            ).status_code
            == 403
        )

        # OWNER and CLIENT cannot call Developer API.
        assert (
            client.get(
                "/api/v1/developer/overview",
                headers=_auth_headers(owner["access_token"]),
            ).status_code
            == 403
        )
        assert (
            client.get(
                "/api/v1/developer/overview",
                headers=_auth_headers(client_auth["access_token"]),
            ).status_code
            == 403
        )

        # Both developers have identical access.
        overview = client.get("/api/v1/developer/overview", headers=headers)
        assert overview.status_code == 200, overview.text
        assert overview.json() == await _expected_overview(database_url)
        second_overview = client.get("/api/v1/developer/overview", headers=second_headers)
        assert second_overview.status_code == 200, second_overview.text
        assert second_overview.json() == overview.json()
        assert client.get("/api/v1/developer/businesses", headers=second_headers).status_code == 200
        assert (
            client.get(
                f"/api/v1/developer/businesses/{setup['business_id']}",
                headers=second_headers,
            ).status_code
            == 200
        )

        # Existing client/owner flows still work.
        assert client.get("/api/v1/auth/me", headers=headers).json()["role"] == "MAIN_DEVELOPER"
        assert (
            client.get("/api/v1/auth/me", headers=_auth_headers(owner["access_token"])).status_code
            == 200
        )
        assert (
            client.get(
                "/api/v1/auth/me",
                headers=_auth_headers(client_auth["access_token"]),
            ).status_code
            == 200
        )

        # Tenant data is still scoped for regular clients.
        first_business = client.get(
            "/api/v1/b/{}/services".format(setup["slug"]),
            headers=_auth_headers(client_auth["access_token"]),
        )
        assert first_business.status_code == 200

        # Known business accounting in the platform list/detail.
        for hour, key in (
            (10, "dev-stats-key-1"),
            (12, "dev-stats-key-2"),
            (14, "dev-stats-key-3"),
        ):
            created = client.post(
                "/api/v1/appointments",
                json={
                    "service_id": str(setup["service_id"]),
                    "master_id": str(setup["master_id"]),
                    "start_at": datetime.combine(day, time(hour), tzinfo=UTC).isoformat(),
                },
                headers={**headers, "Idempotency-Key": key},
            )
            assert created.status_code == 201, created.text
            if hour == 10:
                first_appointment = created.json()
            elif hour == 12:
                second_appointment = created.json()

        cancelled = client.post(
            f"/api/v1/appointments/{first_appointment['id']}/cancel",
            json={"reason": "test"},
            headers=headers,
        )
        assert cancelled.status_code == 200, cancelled.text
        moved = client.post(
            f"/api/v1/appointments/{second_appointment['id']}/reschedule",
            json={"start_at": datetime.combine(day, time(16), tzinfo=UTC).isoformat()},
            headers=headers,
        )
        assert moved.status_code == 200, moved.text

        listed = client.get("/api/v1/developer/businesses", headers=headers)
        assert listed.status_code == 200, listed.text
        item = next(row for row in listed.json() if row["id"] == str(setup["business_id"]))
        assert item["name"] == "МИЗА Тест"
        assert item["status"] == "active"
        assert item["users_count"] == 1
        assert item["clients_count"] == 1
        assert item["members_count"] == 0
        assert item["appointments_count"] == 3
        assert item["currency"] == "RUB"
        assert item["revenue_minor"] == 600000

        detail = client.get(
            f"/api/v1/developer/businesses/{setup['business_id']}",
            headers=headers,
        )
        assert detail.status_code == 200, detail.text
        body = detail.json()
        assert body["users_count"] == 1
        assert body["appointments_count"] == 3
        assert body["active_appointments"] == 2
        assert body["cancelled_appointments"] == 1
        assert body["completed_appointments"] == 0
        assert body["revenue_minor"] == 600000
        assert body["services_count"] == 1
        assert body["masters_count"] == 1
        assert body["timezone"] == "UTC"

        missing = client.get(
            "/api/v1/developer/businesses/00000000-0000-0000-0000-000000000000",
            headers=headers,
        )
        assert missing.status_code == 404


async def test_developer_stats_since_hides_old_data(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    developer_telegram_id = unique_telegram_id()
    future = datetime.now(UTC) + timedelta(days=1)

    with _client(
        database_url,
        main_developer_telegram_id_1=developer_telegram_id,
        developer_stats_since=future,
    ) as client:
        developer = _login(client, setup["slug"], developer_telegram_id)
        headers = _auth_headers(developer["access_token"])

        overview = client.get("/api/v1/developer/overview", headers=headers)
        assert overview.status_code == 200, overview.text
        body = overview.json()
        assert body["businesses"] == 0
        assert body["users"] == 0
        assert body["appointments"] == 0
        assert body["revenue_minor"] == 0
        assert body["stats_since"] is not None
        assert body["stats_since"].startswith(future.date().isoformat())

        businesses = client.get("/api/v1/developer/businesses", headers=headers)
        assert businesses.status_code == 200, businesses.text
        assert businesses.json() == []


async def test_developer_panel_closed_without_configured_ids(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    with _client(
        database_url,
        main_developer_telegram_id_1=None,
        main_developer_telegram_id_2=None,
    ) as client:
        auth = _login(client, setup["slug"], unique_telegram_id())
        assert auth["is_main_developer"] is False
        assert auth["role"] == "CLIENT"
        response = client.get(
            "/api/v1/developer/overview",
            headers=_auth_headers(auth["access_token"]),
        )
        assert response.status_code == 403
