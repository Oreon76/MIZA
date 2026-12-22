from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject

from app.bot.services.users import user_ref

logger = structlog.get_logger(__name__)


class BotLoggingMiddleware(BaseMiddleware):
    """Structured bot logging without message text or raw Telegram ids."""

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        try:
            update_type = getattr(event, "event_type", type(event).__name__)
        except Exception:
            update_type = "unknown"
        logger.info(
            "bot_update",
            update_type=update_type,
            update_id=getattr(event, "update_id", None),
            user_ref=user_ref(user.id) if user is not None else None,
        )
        return await handler(event, data)
