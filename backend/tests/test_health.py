import asyncio

from fakeredis.aioredis import FakeRedis
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def _client(database_url: str) -> TestClient:
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        log_format="console",
        secret_key="test-secret-key-for-foundation-only",
        bot_token="123456:test-bot-token",
        redis_url="redis://localhost:6379/0",
    )
    return TestClient(create_app(settings, redis_client=FakeRedis(decode_responses=True)))


def test_live_and_ready(database_url: str) -> None:
    with _client(database_url) as client:
        live = client.get("/health/live")
        assert live.status_code == 200
        assert live.json()["status"] == "ok"
        assert live.headers["X-Request-ID"]

        ready = client.get("/health/ready")
        assert ready.status_code == 200
        assert ready.json() == {
            "status": "ready",
            "checks": {"database": "ok", "redis": "ok"},
        }


def test_worker_health_requires_heartbeat(database_url: str) -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        database_url=database_url,
        log_format="console",
        secret_key="test-secret-key-for-foundation-only",
        bot_token="123456:test-bot-token",
    )
    redis = FakeRedis(decode_responses=True)
    with TestClient(create_app(settings, redis_client=redis)) as client:
        missing = client.get("/health/worker")
        assert missing.status_code == 503
        assert missing.json()["checks"]["worker"] == "no_heartbeat"

        asyncio.run(redis.set("notification:worker:heartbeat", "2026-11-27T00:00:00+00:00"))
        ready = client.get("/health/worker")
        assert ready.status_code == 200
        assert ready.json() == {"status": "ready", "checks": {"worker": "ok"}}


def test_meta_and_root(database_url: str) -> None:
    with _client(database_url) as client:
        meta = client.get("/api/v1/meta")
        assert meta.status_code == 200
        assert meta.json()["service"] == "MIZA API"

        root = client.get("/")
        assert root.status_code == 200
        assert root.json()["status"] == "ok"


def test_problem_json_404(database_url: str) -> None:
    with _client(database_url) as client:
        response = client.get("/does-not-exist")
        assert response.status_code == 404
        assert response.headers["content-type"].startswith("application/problem+json")
        body = response.json()
        assert body["code"] == "NOT_FOUND"
        assert body["request_id"]


def test_request_id_is_echoed(database_url: str) -> None:
    with _client(database_url) as client:
        response = client.get("/health/live", headers={"X-Request-ID": "test-request-1"})
        assert response.headers["X-Request-ID"] == "test-request-1"
