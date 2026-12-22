from __future__ import annotations

import asyncio
import time
from unittest.mock import AsyncMock

from fakeredis.aioredis import FakeRedis
from fastapi.testclient import TestClient

from app.core.config import BotMode, Settings
from app.main import create_app
from tests.bot_utils import bot_settings


def _webhook_settings(database_url: str) -> Settings:
    return bot_settings(
        database_url,
        bot_mode=BotMode.webhook,
        bot_webhook_url="https://app.example.test/api/v1/telegram/webhook",
        bot_webhook_secret="x" * 32,
    )


def _update_payload() -> dict[str, object]:
    return {
        "update_id": 1,
        "message": {
            "message_id": 1,
            "date": int(time.time()),
            "chat": {"id": 123, "type": "private"},
            "from": {"id": 123, "is_bot": False, "first_name": "Test"},
            "text": "/start",
        },
    }


def test_webhook_rejects_wrong_secret(database_url: str) -> None:
    redis = FakeRedis(decode_responses=True)
    app = create_app(_webhook_settings(database_url), redis_client=redis)
    try:
        with TestClient(app) as client:
            app.state.bot_dispatcher = type("FakeDispatcher", (), {"feed_update": AsyncMock()})()
            response = client.post(
                "/api/v1/telegram/webhook",
                json=_update_payload(),
                headers={"X-Telegram-Bot-Api-Secret-Token": "wrong"},
            )
            assert response.status_code == 403
            assert response.json()["code"] == "WEBHOOK_UNAUTHORIZED"
            assert app.state.bot_dispatcher.feed_update.await_count == 0
    finally:
        asyncio.run(redis.aclose())


def test_webhook_feeds_update_with_correct_secret(database_url: str) -> None:
    redis = FakeRedis(decode_responses=True)
    app = create_app(_webhook_settings(database_url), redis_client=redis)
    try:
        with TestClient(app) as client:
            fake_dispatcher = type(
                "FakeDispatcher", (), {"feed_update": AsyncMock(return_value=None)}
            )()
            app.state.bot_dispatcher = fake_dispatcher
            response = client.post(
                "/api/v1/telegram/webhook",
                json=_update_payload(),
                headers={"X-Telegram-Bot-Api-Secret-Token": "x" * 32},
            )
            assert response.status_code == 200
            assert response.json() == {"ok": True}
            assert fake_dispatcher.feed_update.await_count == 1
    finally:
        asyncio.run(redis.aclose())


def test_webhook_is_hidden_when_polling(database_url: str) -> None:
    redis = FakeRedis(decode_responses=True)
    settings = bot_settings(database_url, bot_mode=BotMode.polling)
    app = create_app(settings, redis_client=redis)
    try:
        with TestClient(app) as client:
            response = client.post(
                "/api/v1/telegram/webhook",
                json=_update_payload(),
                headers={"X-Telegram-Bot-Api-Secret-Token": "x" * 32},
            )
            assert response.status_code == 404
            assert response.json()["code"] == "WEBHOOK_DISABLED"
    finally:
        asyncio.run(redis.aclose())
