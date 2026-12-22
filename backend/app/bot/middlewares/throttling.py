from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

import structlog
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject
from redis.exceptions import RedisError

from app.bot.services.users import user_ref
from app.infrastructure.redis.client import RedisStore

logger = structlog.get_logger(__name__)


class ThrottlingMiddleware(BaseMiddleware):
    """Per-user anti-flood for bot updates.

    Bot throttling fails open if Redis is unavailable: a temporary Redis outage
    must not make the bot silent. Auth endpoints remain fail-closed.
    """

    def __init__(
        self,
        redis: RedisStore | None,
        *,
        limit: int,
        window_seconds: int = 60,
    ) -> None:
        self._redis = redis
        self._limit = limit
        self._window = window_seconds

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        user = data.get("event_from_user")
        if self._redis is None or user is None:
            return await handler(event, data)

        key = f"bot:throttle:{user.id}"
        try:
            count = await self._redis.incr(key)
            if count == 1:
                await self._redis.expire(key, self._window)
        except RedisError:
            logger.warning("bot_throttle_unavailable", user_ref=user_ref(user.id))
            return await handler(event, data)

        if count > self._limit:
            logger.warning("bot_rate_limited", user_ref=user_ref(user.id))
            return None
        return await handler(event, data)
