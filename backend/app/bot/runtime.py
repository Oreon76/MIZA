from __future__ import annotations

import structlog
from aiogram import Bot, Dispatcher

from app.bot.factory import create_bot, create_dispatcher, create_storage, setup_bot_profile
from app.core.config import BotMode, Settings
from app.infrastructure.db.session import Database
from app.infrastructure.redis.client import RedisStore, create_redis

logger = structlog.get_logger(__name__)


async def register_webhook(bot: Bot, dispatcher: Dispatcher, settings: Settings) -> None:
    if not settings.bot_webhook_url or not settings.bot_webhook_secret:
        raise RuntimeError("BOT_WEBHOOK_URL and BOT_WEBHOOK_SECRET are required")
    await bot.set_webhook(
        url=settings.bot_webhook_url,
        secret_token=settings.bot_webhook_secret,
        allowed_updates=dispatcher.resolve_used_update_types(),
        drop_pending_updates=False,
    )
    logger.info("bot_webhook_registered", url=settings.bot_webhook_url)


async def run_polling(settings: Settings) -> None:
    if settings.bot_mode is not BotMode.polling:
        raise RuntimeError("run_polling requires BOT_MODE=polling")
    if settings.app_env.value == "production":
        raise RuntimeError("polling is not allowed in production; use webhook")

    database = Database(settings.database_url, echo=settings.database_echo)
    bot = create_bot(settings)
    redis: RedisStore | None = create_redis(settings.redis_url) if settings.redis_url else None
    storage = create_storage(settings)
    dispatcher = create_dispatcher(
        settings,
        database.session_factory,
        storage=storage,
        redis=redis,
    )

    try:
        await database.check()
        if redis is not None:
            await redis.ping()
        # getUpdates and webhooks are mutually exclusive.
        await bot.delete_webhook(drop_pending_updates=False)
        await setup_bot_profile(bot, settings)
        logger.info("bot_polling_started", environment=settings.app_env.value)
        await dispatcher.start_polling(
            bot,
            allowed_updates=dispatcher.resolve_used_update_types(),
            close_bot_session=False,
        )
    finally:
        logger.info("bot_polling_stopped")
        await storage.close()
        if redis is not None:
            await redis.aclose()
        await bot.session.close()
        await database.dispose()
