from __future__ import annotations

import structlog
from aiogram.exceptions import TelegramAPIError
from aiogram.types import ErrorEvent, Message

from app.bot.services.users import user_ref
from app.bot.texts import error_text, unknown_text

logger = structlog.get_logger(__name__)


async def unknown_handler(message: Message) -> None:
    await message.answer(unknown_text())


async def error_handler(event: ErrorEvent) -> bool:
    update = event.update
    user = update.message.from_user if update.message else None
    if user is None and update.callback_query is not None:
        user = update.callback_query.from_user

    logger.error(
        "bot_handler_error",
        update_id=update.update_id,
        error_type=type(event.exception).__name__,
        user_ref=user_ref(user.id) if user is not None else None,
    )

    if isinstance(event.exception, TelegramAPIError):
        # Telegram/network failures must not trigger another message loop.
        return True

    try:
        if update.message is not None:
            await update.message.answer(error_text())
        elif update.callback_query is not None:
            await update.callback_query.answer(error_text(), show_alert=True)
    except Exception:
        logger.warning("bot_error_reply_failed", update_id=update.update_id)
    return True
