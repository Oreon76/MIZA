from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import asyncpg
from fakeredis.aioredis import FakeRedis
from fastapi.testclient import TestClient

from app.main import create_app
from tests.auth_utils import build_init_data, unique_telegram_id
from tests.booking_utils import app_settings, create_booking_setup, next_weekday

BOOKING_DAY = next_weekday(date(2026, 12, 7), 1)


def _headers(token: str, key: str | None = None) -> dict[str, str]:
    headers = {"Authorization": f"Bearer {token}"}
    if key:
        headers["Idempotency-Key"] = key
    return headers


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


async def test_public_catalog_and_availability(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(app_settings(database_url), redis_client=redis)) as client:
            services = client.get(f"/api/v1/b/{setup['slug']}/services")
            assert services.status_code == 200
            assert services.json()[0]["id"] == str(setup["service_id"])
            assert services.json()[0]["price_minor"] == 300000
            assert services.json()[0]["price_from"] is False

            masters = client.get(
                f"/api/v1/b/{setup['slug']}/masters",
                params={"service_id": str(setup["service_id"])},
            )
            assert masters.status_code == 200
            assert masters.json()[0]["name"] == "Иван Петров"
            assert masters.json()[0]["services"] == ["Мужская стрижка"]
            assert masters.json()[0]["reviews_count"] == 0
            assert masters.json()[0]["rating_average"] is None

            availability = client.get(
                f"/api/v1/b/{setup['slug']}/availability",
                params={
                    "service_id": str(setup["service_id"]),
                    "master_id": str(setup["master_id"]),
                    "from": BOOKING_DAY.isoformat(),
                    "to": BOOKING_DAY.isoformat(),
                },
            )
            assert availability.status_code == 200, availability.text
            body = availability.json()
            assert body["timezone"] == "UTC"
            assert body["days"][0]["is_available"] is True
            first_slot = datetime.fromisoformat(body["days"][0]["slots"][0]["start_at"])
            assert first_slot.hour == 10
            assert first_slot.minute == 0
    finally:
        await redis.aclose()


async def test_create_cancel_and_snapshot(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    redis = FakeRedis(decode_responses=True)
    telegram_id = unique_telegram_id()
    try:
        with TestClient(create_app(app_settings(database_url), redis_client=redis)) as client:
            auth = await _login(client, setup["slug"], telegram_id)
            start_at = datetime.combine(BOOKING_DAY, time(10), tzinfo=UTC).isoformat()
            body = {
                "service_id": str(setup["service_id"]),
                "master_id": str(setup["master_id"]),
                "start_at": start_at,
                "client_comment": "Короткая стрижка",
            }
            created = client.post(
                "/api/v1/appointments",
                json=body,
                headers=_headers(auth["access_token"], "api-booking-key-1"),
            )
            assert created.status_code == 201, created.text
            appointment = created.json()
            assert appointment["status"] == "CONFIRMED"
            assert appointment["price_minor"] == 300000
            assert appointment["service"]["name"] == "Мужская стрижка"
            assert appointment["master"]["name"] == "Иван Петров"
            assert appointment["can_cancel"] is True

            repeated = client.post(
                "/api/v1/appointments",
                json=body,
                headers=_headers(auth["access_token"], "api-booking-key-1"),
            )
            assert repeated.status_code == 201
            assert repeated.json()["id"] == appointment["id"]

            conflict = client.post(
                "/api/v1/appointments",
                json={
                    **body,
                    "start_at": datetime.combine(BOOKING_DAY, time(11), tzinfo=UTC).isoformat(),
                },
                headers=_headers(auth["access_token"], "api-booking-key-1"),
            )
            assert conflict.status_code == 409
            assert conflict.json()["code"] == "IDEMPOTENCY_CONFLICT"

            upcoming = client.get(
                "/api/v1/me/appointments",
                params={"scope": "upcoming"},
                headers=_headers(auth["access_token"]),
            )
            assert upcoming.status_code == 200
            assert upcoming.json()["items"][0]["id"] == appointment["id"]

            conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
            try:
                await conn.execute(
                    "UPDATE services SET price_minor = 999900 WHERE id = $1",
                    setup["service_id"],
                )
            finally:
                await conn.close()

            detail = client.get(
                f"/api/v1/me/appointments/{appointment['id']}",
                headers=_headers(auth["access_token"]),
            )
            assert detail.status_code == 200
            assert detail.json()["price_minor"] == 300000

            cancelled = client.post(
                f"/api/v1/appointments/{appointment['id']}/cancel",
                json={"reason": "Не смогу прийти"},
                headers=_headers(auth["access_token"]),
            )
            assert cancelled.status_code == 200, cancelled.text
            assert cancelled.json()["status"] == "CANCELLED_BY_CLIENT"

            history = client.get(
                "/api/v1/me/appointments",
                params={"scope": "past"},
                headers=_headers(auth["access_token"]),
            )
            assert history.status_code == 200
            assert history.json()["items"][0]["status"] == "CANCELLED_BY_CLIENT"
    finally:
        await redis.aclose()


async def test_reschedule_endpoint(database_url: str) -> None:
    setup = await create_booking_setup(
        database_url,
        cancellation_cutoff_minutes=0,
        reschedule_cutoff_minutes=0,
    )
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(app_settings(database_url), redis_client=redis)) as client:
            auth = await _login(client, setup["slug"], unique_telegram_id())
            created = client.post(
                "/api/v1/appointments",
                json={
                    "service_id": str(setup["service_id"]),
                    "master_id": str(setup["master_id"]),
                    "start_at": datetime.combine(BOOKING_DAY, time(10), tzinfo=UTC).isoformat(),
                },
                headers=_headers(auth["access_token"], "api-reschedule-key-1"),
            )
            assert created.status_code == 201, created.text
            appointment = created.json()

            moved = client.post(
                f"/api/v1/appointments/{appointment['id']}/reschedule",
                json={"start_at": datetime.combine(BOOKING_DAY, time(12), tzinfo=UTC).isoformat()},
                headers=_headers(auth["access_token"]),
            )
            assert moved.status_code == 200, moved.text
            new_appointment = moved.json()
            assert new_appointment["id"] != appointment["id"]
            assert new_appointment["status"] == "CONFIRMED"
            assert new_appointment["rescheduled_from_id"] == appointment["id"]

            old = client.get(
                f"/api/v1/me/appointments/{appointment['id']}",
                headers=_headers(auth["access_token"]),
            )
            assert old.status_code == 200
            assert old.json()["status"] == "RESCHEDULED"
    finally:
        await redis.aclose()


async def test_profile_appointment_stats(database_url: str) -> None:
    stats_day = next_weekday(date.today() + timedelta(days=1), 1)
    setup = await create_booking_setup(
        database_url,
        cancellation_cutoff_minutes=0,
        reschedule_cutoff_minutes=0,
    )
    other_setup = await create_booking_setup(database_url)
    redis = FakeRedis(decode_responses=True)
    telegram_id = unique_telegram_id()

    def start_at(hour: int) -> str:
        return datetime.combine(stats_day, time(hour), tzinfo=UTC).isoformat()

    try:
        with TestClient(create_app(app_settings(database_url), redis_client=redis)) as client:
            auth = await _login(client, setup["slug"], telegram_id)

            def stats(token: str) -> dict[str, Any]:
                response = client.get(
                    "/api/v1/me/appointments/stats",
                    headers=_headers(token),
                )
                assert response.status_code == 200, response.text
                return response.json()

            def create(hour: int, key: str) -> dict[str, Any]:
                response = client.post(
                    "/api/v1/appointments",
                    json={
                        "service_id": str(setup["service_id"]),
                        "master_id": str(setup["master_id"]),
                        "start_at": start_at(hour),
                    },
                    headers=_headers(auth["access_token"], key),
                )
                return {"status": response.status_code, "body": response.json()}

            assert stats(auth["access_token"]) == {"appointments": 0, "visits": 0}

            first = create(10, "stats-key-1")
            assert first["status"] == 201, first
            assert stats(auth["access_token"])["appointments"] == 1

            second = create(11, "stats-key-2")
            third = create(13, "stats-key-3")
            assert second["status"] == 201, second
            assert third["status"] == 201, third
            assert stats(auth["access_token"])["appointments"] == 3

            repeated = create(10, "stats-key-1")
            assert repeated["status"] == 201, repeated
            assert repeated["body"]["id"] == first["body"]["id"]
            assert stats(auth["access_token"])["appointments"] == 3

            failed = create(10, "stats-key-4")
            assert failed["status"] == 409, failed
            assert stats(auth["access_token"])["appointments"] == 3

            cancelled = client.post(
                f"/api/v1/appointments/{first['body']['id']}/cancel",
                json={"reason": "Не смогу прийти"},
                headers=_headers(auth["access_token"]),
            )
            assert cancelled.status_code == 200, cancelled.text
            assert stats(auth["access_token"])["appointments"] == 2

            moved = client.post(
                f"/api/v1/appointments/{second['body']['id']}/reschedule",
                json={"start_at": start_at(15)},
                headers=_headers(auth["access_token"]),
            )
            assert moved.status_code == 200, moved.text
            assert stats(auth["access_token"])["appointments"] == 2

            reconnect = await _login(client, setup["slug"], telegram_id)
            assert stats(reconnect["access_token"])["appointments"] == 2

            other_client = await _login(client, setup["slug"], unique_telegram_id())
            assert stats(other_client["access_token"]) == {"appointments": 0, "visits": 0}

            other_business = await _login(client, other_setup["slug"], telegram_id)
            assert stats(other_business["access_token"]) == {"appointments": 0, "visits": 0}

            conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
            try:
                await conn.execute(
                    "UPDATE appointments SET status = 'COMPLETED' WHERE id = $1",
                    moved.json()["id"],
                )
            finally:
                await conn.close()
            assert stats(auth["access_token"]) == {"appointments": 2, "visits": 1}
    finally:
        await redis.aclose()


async def test_invalid_booking_request(database_url: str) -> None:
    setup = await create_booking_setup(database_url)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(app_settings(database_url), redis_client=redis)) as client:
            auth = await _login(client, setup["slug"], unique_telegram_id())
            body = {
                "service_id": str(setup["service_id"]),
                "master_id": str(setup["master_id"]),
                "start_at": "2020-01-01T10:00:00+00:00",
            }
            missing_key = client.post(
                "/api/v1/appointments",
                json=body,
                headers={"Authorization": f"Bearer {auth['access_token']}"},
            )
            assert missing_key.status_code == 422

            past = client.post(
                "/api/v1/appointments",
                json=body,
                headers=_headers(auth["access_token"], "invalid-key-1"),
            )
            assert past.status_code == 409
            assert past.json()["code"] == "BOOKING_CUTOFF"
    finally:
        await redis.aclose()


async def test_tenant_isolation_and_auth(database_url: str) -> None:
    first = await create_booking_setup(database_url)
    second = await create_booking_setup(database_url)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(app_settings(database_url), redis_client=redis)) as client:
            auth_a = await _login(client, first["slug"], unique_telegram_id())
            created = client.post(
                "/api/v1/appointments",
                json={
                    "service_id": str(first["service_id"]),
                    "master_id": str(first["master_id"]),
                    "start_at": datetime.combine(BOOKING_DAY, time(10), tzinfo=UTC).isoformat(),
                },
                headers=_headers(auth_a["access_token"], "isolated-key-1"),
            )
            assert created.status_code == 201, created.text

            unauthorized = client.get("/api/v1/me/appointments")
            assert unauthorized.status_code == 401

            auth_b = await _login(client, second["slug"], unique_telegram_id())
            other = client.get(
                f"/api/v1/me/appointments/{created.json()['id']}",
                headers=_headers(auth_b["access_token"]),
            )
            assert other.status_code == 404
            assert other.json()["code"] == "NOT_FOUND"

            cancel_other = client.post(
                f"/api/v1/appointments/{created.json()['id']}/cancel",
                json={},
                headers=_headers(auth_b["access_token"]),
            )
            assert cancel_other.status_code == 404
    finally:
        await redis.aclose()
