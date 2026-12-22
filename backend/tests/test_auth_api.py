from __future__ import annotations

import hashlib
from typing import Annotated
from uuid import UUID

import asyncpg
import pytest
from fakeredis.aioredis import FakeRedis
from fastapi import Depends
from fastapi.testclient import TestClient

from app.api.deps import require_owner
from app.application.auth.service import AuthContext
from app.application.auth.tokens import JwtService
from app.core.config import Settings
from app.main import create_app
from tests.auth_utils import (
    TEST_BOT_TOKEN,
    TEST_SECRET,
    build_init_data,
    bump_auth_version,
    create_business,
    create_owner,
    unique_slug,
    unique_telegram_id,
)


def _settings(database_url: str, **overrides: object) -> Settings:
    values: dict[str, object] = {
        "_env_file": None,
        "app_env": "test",
        "database_url": database_url,
        "bot_token": TEST_BOT_TOKEN,
        "secret_key": TEST_SECRET,
        "redis_url": "redis://localhost:6379/0",
        "auth_rate_limit_per_minute": 1000,
        "auth_refresh_rate_limit_per_minute": 1000,
        "auth_logout_rate_limit_per_minute": 1000,
    }
    values.update(overrides)
    return Settings(**values)  # type: ignore[arg-type]


def _login(
    client: TestClient,
    *,
    telegram_id: int,
    slug: str,
    init_data: str | None = None,
) -> dict[str, object]:
    response = client.post(
        "/api/v1/auth/telegram",
        json={
            "init_data": init_data or build_init_data(telegram_id=telegram_id),
            "business_slug": slug,
        },
    )
    return response.json()


def _owner_probe_app(settings: Settings, redis: FakeRedis) -> TestClient:
    app = create_app(settings, redis_client=redis)

    @app.get("/test/owner")
    async def owner_probe(
        auth: Annotated[AuthContext, Depends(require_owner)],
    ) -> dict[str, str]:
        return {"role": auth.role}

    return TestClient(app)


@pytest.mark.asyncio
async def test_client_login_and_me(database_url: str) -> None:
    slug = unique_slug("client")
    telegram_id = unique_telegram_id()
    await create_business(database_url, slug)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(_settings(database_url), redis_client=redis)) as client:
            body = _login(client, telegram_id=telegram_id, slug=slug)
            assert body["role"] == "CLIENT"
            assert body["business"]["slug"] == slug
            assert body["access_token"]
            assert body["refresh_token"]

            me = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {body['access_token']}"},
            )
            assert me.status_code == 200
            assert me.json()["role"] == "CLIENT"
            assert me.json()["user"]["telegram_id"] == telegram_id

            no_token = client.get("/api/v1/auth/me")
            assert no_token.status_code == 401
            assert no_token.json()["code"] == "AUTH_REQUIRED"
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_owner_role_and_probe(database_url: str) -> None:
    slug = unique_slug("owner")
    owner_tg = unique_telegram_id()
    client_tg = unique_telegram_id()
    business_id = await create_business(database_url, slug)
    await create_owner(database_url, business_id, owner_tg)
    redis = FakeRedis(decode_responses=True)
    try:
        with _owner_probe_app(_settings(database_url), redis) as client:
            owner = _login(client, telegram_id=owner_tg, slug=slug)
            assert owner["role"] == "OWNER"
            probe = client.get(
                "/test/owner",
                headers={"Authorization": f"Bearer {owner['access_token']}"},
            )
            assert probe.status_code == 200
            assert probe.json() == {"role": "OWNER"}

            normal = _login(client, telegram_id=client_tg, slug=slug)
            assert normal["role"] == "CLIENT"
            denied = client.get(
                "/test/owner",
                headers={"Authorization": f"Bearer {normal['access_token']}"},
            )
            assert denied.status_code == 403
            assert denied.json()["code"] == "ROLE_REQUIRED"
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_tenant_resolution_and_no_role_escalation(database_url: str) -> None:
    slug_a = unique_slug("tenant-a")
    slug_b = unique_slug("tenant-b")
    owner_tg = unique_telegram_id()
    business_a = await create_business(database_url, slug_a)
    await create_business(database_url, slug_b)
    await create_owner(database_url, business_a, owner_tg)
    redis = FakeRedis(decode_responses=True)
    try:
        with _owner_probe_app(_settings(database_url), redis) as client:
            in_a = _login(client, telegram_id=owner_tg, slug=slug_a)
            assert in_a["role"] == "OWNER"
            assert in_a["business"]["slug"] == slug_a

            in_b = _login(client, telegram_id=owner_tg, slug=slug_b)
            assert in_b["role"] == "CLIENT"
            assert in_b["business"]["slug"] == slug_b
            denied = client.get(
                "/test/owner",
                headers={"Authorization": f"Bearer {in_b['access_token']}"},
            )
            assert denied.status_code == 403

            # start_param is only a routing hint; it cannot grant OWNER.
            start_init = build_init_data(
                telegram_id=owner_tg,
                start_param=f"b_{slug_b}",
            )
            response = client.post(
                "/api/v1/auth/telegram",
                json={"init_data": start_init},
            )
            assert response.status_code == 200
            assert response.json()["business"]["slug"] == slug_b
            assert response.json()["role"] == "CLIENT"
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_refresh_rotation_and_reuse_revokes_family(database_url: str) -> None:
    slug = unique_slug("refresh")
    telegram_id = unique_telegram_id()
    await create_business(database_url, slug)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(_settings(database_url), redis_client=redis)) as client:
            login = _login(client, telegram_id=telegram_id, slug=slug)
            old_refresh = login["refresh_token"]
            refreshed = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": old_refresh},
            )
            assert refreshed.status_code == 200
            new_refresh = refreshed.json()["refresh_token"]
            assert new_refresh != old_refresh

            conn = await asyncpg.connect(database_url.replace("+asyncpg", ""))
            try:
                stored = await conn.fetchval(
                    "SELECT token_hash FROM refresh_tokens WHERE token_hash = $1",
                    hashlib.sha256(new_refresh.encode()).hexdigest(),
                )
                assert stored is not None
                assert stored != new_refresh
            finally:
                await conn.close()

            reused = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": old_refresh},
            )
            assert reused.status_code == 401
            assert reused.json()["code"] == "REFRESH_TOKEN_REUSED"

            after_reuse = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": new_refresh},
            )
            assert after_reuse.status_code == 401
            assert after_reuse.json()["code"] == "REFRESH_TOKEN_REUSED"
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_logout_revokes_refresh(database_url: str) -> None:
    slug = unique_slug("logout")
    telegram_id = unique_telegram_id()
    await create_business(database_url, slug)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(_settings(database_url), redis_client=redis)) as client:
            login = _login(client, telegram_id=telegram_id, slug=slug)
            logout = client.post(
                "/api/v1/auth/logout",
                json={"refresh_token": login["refresh_token"]},
            )
            assert logout.status_code == 204
            refresh = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": login["refresh_token"]},
            )
            assert refresh.status_code == 401
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_role_change_revokes_old_access(database_url: str) -> None:
    slug = unique_slug("version")
    owner_tg = unique_telegram_id()
    business_id = await create_business(database_url, slug)
    user_id = await create_owner(database_url, business_id, owner_tg)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(_settings(database_url), redis_client=redis)) as client:
            login = _login(client, telegram_id=owner_tg, slug=slug)
            assert login["role"] == "OWNER"
            headers = {"Authorization": f"Bearer {login['access_token']}"}
            assert client.get("/api/v1/auth/me", headers=headers).status_code == 200

            await bump_auth_version(database_url, user_id, 2)
            revoked = client.get("/api/v1/auth/me", headers=headers)
            assert revoked.status_code == 401
            assert revoked.json()["code"] == "SESSION_REVOKED"

            refresh = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": login["refresh_token"]},
            )
            assert refresh.status_code == 401
            assert refresh.json()["code"] == "SESSION_REVOKED"
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_expired_access_and_refresh(database_url: str) -> None:
    slug = unique_slug("expiry")
    telegram_id = unique_telegram_id()
    await create_business(database_url, slug)
    settings = _settings(database_url)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(settings, redis_client=redis)) as client:
            login = _login(client, telegram_id=telegram_id, slug=slug)
            jwt = JwtService(
                secret=TEST_SECRET,
                issuer=settings.jwt_issuer,
                audience=settings.jwt_audience,
                access_ttl_seconds=settings.access_token_ttl_seconds,
                refresh_ttl_days=settings.refresh_token_ttl_days,
            )
            expired_access = jwt.issue_access(
                user_id=UUID(login["user"]["id"]),  # type: ignore[arg-type]
                telegram_id=telegram_id,
                business_id=UUID(login["business"]["id"]),  # type: ignore[arg-type]
                role="CLIENT",
                auth_version=1,
                ttl_seconds=-1,
            ).token
            me = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {expired_access}"},
            )
            assert me.status_code == 401

            expired_refresh = jwt.issue_refresh(
                user_id=UUID(login["user"]["id"]),  # type: ignore[arg-type]
                business_id=UUID(login["business"]["id"]),  # type: ignore[arg-type]
                family_id=UUID(int=1),
                auth_version=1,
                ttl_seconds=-1,
            ).token
            refreshed = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": expired_refresh},
            )
            assert refreshed.status_code == 401
            assert refreshed.json()["code"] == "REFRESH_TOKEN_EXPIRED"

            wrong_type = client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": login["access_token"]},
            )
            assert wrong_type.status_code == 401
            assert wrong_type.json()["code"] == "REFRESH_TOKEN_INVALID"
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_replay_and_invalid_init_data(database_url: str) -> None:
    slug = unique_slug("replay")
    telegram_id = unique_telegram_id()
    await create_business(database_url, slug)
    redis = FakeRedis(decode_responses=True)
    try:
        with TestClient(create_app(_settings(database_url), redis_client=redis)) as client:
            raw = build_init_data(telegram_id=telegram_id)
            first = client.post(
                "/api/v1/auth/telegram",
                json={"init_data": raw, "business_slug": slug},
            )
            assert first.status_code == 200
            second = client.post(
                "/api/v1/auth/telegram",
                json={"init_data": raw, "business_slug": slug},
            )
            assert second.status_code == 401
            assert second.json()["code"] == "INIT_DATA_REPLAY"

            bad = client.post(
                "/api/v1/auth/telegram",
                json={"init_data": "auth_date=1&hash=bad", "business_slug": slug},
            )
            assert bad.status_code == 401
            assert bad.json()["code"] == "INIT_DATA_INVALID"

            empty = client.post(
                "/api/v1/auth/telegram",
                json={"init_data": "", "business_slug": slug},
            )
            assert empty.status_code == 422
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_rate_limit_auth_endpoint(database_url: str) -> None:
    slug = unique_slug("rate")
    await create_business(database_url, slug)
    redis = FakeRedis(decode_responses=True)
    settings = _settings(database_url, auth_rate_limit_per_minute=2)
    try:
        with TestClient(create_app(settings, redis_client=redis)) as client:
            for _index in range(2):
                response = client.post(
                    "/api/v1/auth/telegram",
                    json={
                        "init_data": build_init_data(telegram_id=unique_telegram_id()),
                        "business_slug": slug,
                    },
                )
                assert response.status_code == 200, response.text
            limited = client.post(
                "/api/v1/auth/telegram",
                json={
                    "init_data": build_init_data(telegram_id=unique_telegram_id()),
                    "business_slug": slug,
                },
            )
            assert limited.status_code == 429
            assert limited.json()["code"] == "RATE_LIMITED"
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_redis_unavailable_fails_closed(database_url: str) -> None:
    slug = unique_slug("no-redis")
    await create_business(database_url, slug)
    settings = _settings(database_url, redis_url=None)
    with TestClient(create_app(settings, redis_client=None)) as client:
        response = client.post(
            "/api/v1/auth/telegram",
            json={
                "init_data": build_init_data(telegram_id=unique_telegram_id()),
                "business_slug": slug,
            },
        )
        assert response.status_code == 503
        assert response.json()["code"] == "AUTH_UNAVAILABLE"


@pytest.mark.asyncio
async def test_dev_login_and_me(database_url: str) -> None:
    slug = unique_slug("dev-auth")
    await create_business(database_url, slug)
    telegram_id = unique_telegram_id()
    redis = FakeRedis(decode_responses=True)
    settings = _settings(
        database_url,
        dev_auth_enabled=True,
        dev_auth_telegram_id=telegram_id,
    )
    try:
        with TestClient(create_app(settings, redis_client=redis)) as client:
            response = client.post("/api/v1/auth/dev", json={"business_slug": slug})
            assert response.status_code == 200, response.text
            body = response.json()
            assert body["role"] == "CLIENT"
            assert body["business"]["slug"] == slug
            assert body["user"]["telegram_id"] == telegram_id
            assert body["access_token"]

            me = client.get(
                "/api/v1/auth/me",
                headers={"Authorization": f"Bearer {body['access_token']}"},
            )
            assert me.status_code == 200
            assert me.json()["user"]["telegram_id"] == telegram_id
    finally:
        await redis.aclose()


@pytest.mark.asyncio
async def test_dev_login_disabled(database_url: str) -> None:
    slug = unique_slug("dev-auth-off")
    await create_business(database_url, slug)
    redis = FakeRedis(decode_responses=True)
    settings = _settings(database_url, dev_auth_enabled=False)
    try:
        with TestClient(create_app(settings, redis_client=redis)) as client:
            response = client.post("/api/v1/auth/dev", json={"business_slug": slug})
            assert response.status_code == 404
    finally:
        await redis.aclose()
