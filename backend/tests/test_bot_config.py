from __future__ import annotations

import pytest
from aiogram.types import Update
from pydantic import ValidationError

from app.bot.factory import create_bot
from app.bot.middlewares.logging import BotLoggingMiddleware
from app.core.config import BotMode, Settings
from tests.bot_utils import bot_settings

PRODUCTION_VALUES = {
    "_env_file": None,
    "app_env": "production",
    "secret_key": "x" * 40,
    "database_url": "postgresql+asyncpg://user:pass@db:5432/miza",
    "redis_url": "redis://redis:6379/0",
    "bot_token": "123456:TEST",
}


def test_bot_disabled_by_default(database_url: str) -> None:
    settings = bot_settings(database_url)
    assert settings.bot_mode is BotMode.disabled


def test_polling_is_allowed_in_development(database_url: str) -> None:
    settings = bot_settings(database_url, bot_mode=BotMode.polling)
    assert settings.bot_mode is BotMode.polling


def test_polling_is_rejected_in_production() -> None:
    with pytest.raises(ValidationError):
        Settings(**PRODUCTION_VALUES, bot_mode=BotMode.polling)  # type: ignore[arg-type]


def test_webhook_requires_url_and_secret() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="test",
            bot_token="123456:TEST",
            bot_mode=BotMode.webhook,
        )


def test_webhook_accepts_safe_values() -> None:
    settings = Settings(
        _env_file=None,
        app_env="test",
        bot_token="123456:TEST",
        bot_mode=BotMode.webhook,
        bot_webhook_url="https://app.example.test/api/v1/telegram/webhook",
        bot_webhook_secret="x" * 32,
    )
    assert settings.bot_mode is BotMode.webhook


def test_mini_app_url_requires_https() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            app_env="test",
            bot_token="123456:TEST",
            mini_app_url="http://localhost:5173",
        )


def test_create_bot_requires_token(database_url: str) -> None:
    settings = bot_settings(database_url, bot_token=None)
    with pytest.raises(ValueError):
        create_bot(settings)


def test_create_bot_uses_html(database_url: str) -> None:
    settings = bot_settings(database_url)
    bot = create_bot(settings)
    assert bot.default.parse_mode == "HTML"


@pytest.mark.asyncio
async def test_logging_middleware_handles_typeless_update() -> None:
    called = False

    async def handler(event: object, data: dict[str, object]) -> None:
        nonlocal called
        called = True

    await BotLoggingMiddleware()(handler, Update(update_id=1), {})  # type: ignore[arg-type]
    assert called
