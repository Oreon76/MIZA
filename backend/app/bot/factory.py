from __future__ import annotations

from collections.abc import Sequence

import structlog
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramAPIError
from aiogram.fsm.storage.base import BaseStorage
from aiogram.fsm.storage.memory import MemoryStorage
from aiogram.fsm.storage.redis import RedisStorage
from aiogram.types import BotCommand, MenuButtonWebApp, WebAppInfo
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.bot.middlewares.context import SettingsMiddleware
from app.bot.middlewares.db import DbSessionMiddleware
from app.bot.middlewares.logging import BotLoggingMiddleware
from app.bot.middlewares.throttling import ThrottlingMiddleware
from app.bot.routers import build_routers
from app.core.config import Settings
from app.infrastructure.redis.client import RedisStore

logger = structlog.get_logger(__name__)

BOT_COMMANDS: Sequence[BotCommand] = (
    BotCommand(command="start", description="Открыть MIZA"),
    BotCommand(command="menu", description="Главное меню"),
    BotCommand(command="help", description="Справка"),
    BotCommand(command="cancel", description="Отменить действие"),
)


def create_bot(settings: Settings) -> Bot:
    if not settings.bot_token:
        raise ValueError("BOT_TOKEN is required to start the bot")
    return Bot(
        token=settings.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )


def create_storage(settings: Settings) -> BaseStorage:
    if settings.redis_url:
        return RedisStorage.from_url(
            settings.redis_url,
            state_ttl=settings.bot_fsm_ttl_seconds,
            data_ttl=settings.bot_fsm_ttl_seconds,
        )
    return MemoryStorage()


def create_dispatcher(
    settings: Settings,
    session_factory: async_sessionmaker[AsyncSession],
    *,
    storage: BaseStorage | None = None,
    redis: RedisStore | None = None,
) -> Dispatcher:
    dispatcher = Dispatcher(storage=storage or create_storage(settings))

    dispatcher.update.outer_middleware(SettingsMiddleware(settings))
    dispatcher.update.outer_middleware(DbSessionMiddleware(session_factory))
    dispatcher.update.outer_middleware(BotLoggingMiddleware())
    throttling = ThrottlingMiddleware(
        redis,
        limit=settings.bot_rate_limit_per_minute,
    )
    dispatcher.message.outer_middleware(throttling)
    dispatcher.callback_query.outer_middleware(throttling)

    for router in build_routers():
        dispatcher.include_router(router)
    return dispatcher


async def setup_bot_profile(bot: Bot, settings: Settings) -> None:
    """Register commands and the Mini App menu button.

    The Main Mini App itself is configured in BotFather; a bot can have only one
    Main Mini App. Tenant routing is passed through ``start_param``.
    """
    try:
        me = await bot.get_me()
        if not getattr(me, "has_main_web_app", False):
            logger.warning("bot_main_mini_app_missing")
    except TelegramAPIError:
        logger.warning("bot_profile_check_failed")

    try:
        await bot.set_my_commands(list(BOT_COMMANDS))
    except TelegramAPIError:
        logger.warning("bot_commands_setup_failed")

    if not settings.mini_app_url:
        logger.warning("bot_mini_app_url_missing")
        return

    try:
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="МИЗА",
                web_app=WebAppInfo(url=settings.mini_app_url),
            )
        )
    except TelegramAPIError:
        logger.warning("bot_menu_button_setup_failed")
